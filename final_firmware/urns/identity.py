# µReticulum Identity
# Key management, encryption, signing

from urns.mem import collect as _gc_collect
import os
import time
from . import const
from .log import log, LOG_VERBOSE, LOG_DEBUG, LOG_ERROR, sl
from .crypto import (
    X25519PrivateKey, X25519PublicKey,
    Ed25519PrivateKey, Ed25519PublicKey,
    Token, sha256, hkdf,
)
from .crypto import ed25519 as _ed25519_backend


def _gc_after_crypto():
    """The pure-Python 25519 fallback churns MBs of bignum temporaries per
    operation; collecting right after keeps peak heap bounded on small boards.
    With the native module there is no such garbage and each collect costs
    ~10ms+ of heap scan per call on a populated heap — skip it."""
    if not _ed25519_backend.have_native():
        _gc_collect()


class Identity:
    CURVE = "Curve25519"
    KEYSIZE = const.KEYSIZE
    RATCHETSIZE = const.RATCHETSIZE
    RATCHET_EXPIRY = const.RATCHET_EXPIRY
    TOKEN_OVERHEAD = const.TOKEN_OVERHEAD
    AES128_BLOCKSIZE = const.AES128_BLOCKSIZE
    HASHLENGTH = const.HASHLENGTH
    SIGLENGTH = const.SIGLENGTH
    NAME_HASH_LENGTH = const.NAME_HASH_LENGTH
    TRUNCATED_HASHLENGTH = const.TRUNCATED_HASHLENGTH
    DERIVED_KEY_LENGTH = const.DERIVED_KEY_LENGTH

    known_destinations = {}
    known_ratchets = {}
    checked = {}                 # destination -> the last announce whose signature was checked (its hash)
    storagepath = "/rns"  # Set by Reticulum.__init__

    # Reticulum 1.6.1 stamps announces: it appends to the app data a marker
    # (0xC1, never at a msgpack object boundary), flags, a 14-byte stamp and
    # the 2-byte link cost. Reference Reticulum hands applications the app
    # data without it, and so does this (1.0.0-beta.85): a 1.6.1 node's name
    # read as its name, not with 18 bytes of stamp after it. The stamp is
    # checked (urns/stamps.py, 1.0.0-beta.92): closed, an announce without
    # one worth the cost is refused; and the link cost a stamped announce
    # carries is kept, for the stamp a link request to it must carry.
    EXT_MARKER = 0xC1
    EXT_LENGTH = 18
    LINK_COSTS_MAX = 64
    link_costs = {}          # destination hash -> the link cost it announces (1/256ths), when it asks one
    # Whether a destination's last announce carried a stamp worth the cost
    # (1.0.0-beta.94): the fifth field of its known_destinations entry,
    # kept on flash with it. Closed, the gate takes a message or a
    # broadcast only from a sender known this way (Identity.stamped): a key
    # heard while the Stump was hybrid, or from a file written before
    # beta.94, isn't enough until that node announces again with a stamp.

    @staticmethod
    def stamp_ext(data):
        """(stamp, link cost in 1/256ths) from the end of a stamped
        announce (its app data is the end of the packet), or None."""
        if data and len(data) >= Identity.EXT_LENGTH:
            t = data[-Identity.EXT_LENGTH:]
            if t[0] == Identity.EXT_MARKER and not (t[-1] & 0x80) and (t[-1] & 0x7F) <= 100:
                return bytes(t[2:16]), ((t[-1] & 0x7F) << 8) | t[-2]
        return None

    @staticmethod
    def _note_link_cost(destination_hash, fp):
        lc = Identity.link_costs
        if fp:
            if destination_hash not in lc and len(lc) >= Identity.LINK_COSTS_MAX:
                lc.pop(next(iter(lc)))
            lc[destination_hash] = fp
        else:
            lc.pop(destination_hash, None)

    @staticmethod
    def without_stamp(app_data):
        if app_data and len(app_data) >= Identity.EXT_LENGTH:
            t = app_data[-Identity.EXT_LENGTH:]
            if t[0] == Identity.EXT_MARKER and not (t[-1] & 0x80) and (t[-1] & 0x7F) <= 100:
                return app_data[:-Identity.EXT_LENGTH] or None
        return app_data

    @staticmethod
    def remember(packet_hash, destination_hash, public_key, app_data=None, stamped=False):
        app_data = Identity.without_stamp(app_data)
        if len(public_key) != Identity.KEYSIZE // 8:
            raise TypeError("Invalid public key size: " + str(len(public_key)))
        kd = Identity.known_destinations
        if (destination_hash not in kd
                and len(kd) >= const.MAX_KNOWN_DESTINATIONS):
            # LRU-by-announce eviction (the timestamp refreshes on every
            # announce). Unbounded growth on a public hub reached 449 entries
            # / 123KB JSON — a 4.5s flash write at persist and an ever-growing
            # boot load. One min-scan per insert (~10ms at the cap): a batched
            # sorted() amortizes to less total work but spikes >100ms in one
            # tick, which reads as UI jank on the T-Deck.
            oldest = None
            oldest_ts = None
            for k in kd:
                ts = kd[k][0]
                if oldest_ts is None or ts < oldest_ts:
                    oldest_ts = ts
                    oldest = k
            if oldest is not None:
                del kd[oldest]
                log("known_destinations at cap, evicted oldest", LOG_DEBUG)
        kd[destination_hash] = [time.time(), packet_hash, public_key, app_data, bool(stamped)]

    @staticmethod
    def admitted(identity):
        """This identity is known from a stamped announce of any of its
        destinations, or it's this Stump's own (1.0.0-beta.98: a link that
        says who it is, on a closed Stump)."""
        try:
            pub = identity.get_public_key()
        except Exception:
            return False
        for e in Identity.known_destinations.values():
            if len(e) > 4 and e[4] and e[2] == pub:
                return True
        from . import transport
        for dest in transport.Transport.destinations:
            try:
                if dest.identity is not None and dest.identity.get_public_key() == pub:
                    return True
            except Exception:
                pass
        return False

    @staticmethod
    def stamped(destination_hash):
        """Its last announce heard carried a stamp worth the cost (or it's
        one of this Stump's own destinations)."""
        e = Identity.known_destinations.get(destination_hash)
        if e is not None:
            return len(e) > 4 and bool(e[4])
        from . import transport
        for dest in transport.Transport.destinations:
            if destination_hash == dest.hash:
                return True
        return False

    _route_bad = {}

    @staticmethod
    def _from_route(dh):
        """The key and name of someone this node kept a route to across a
        restart (1.0.0-beta.159): in the announce kept with it, its signature
        checked again. A board keeps its routes, not its known keys (it has no
        clean shutdown): it had the way to a phone and not its key, and dropped
        every answer to it until its next announce."""
        from .transport import Transport
        e = Transport.path_table.get(dh)
        raw = Transport.get_cached(e[const.IDX_PT_ANNOUNCE]) if e is not None else None
        if raw is None or Identity._route_bad.get(dh) == e[const.IDX_PT_ANNOUNCE]:
            return False
        try:
            from .packet import Packet
            p = Packet(None, raw)
            p.unpack()
            if p.packet_type == const.PKT_ANNOUNCE and p.destination_hash == dh and Identity.validate_announce(p):
                return True
        except Exception as x:
            log("Kept announce not read: " + str(x), LOG_ERROR)
        if len(Identity._route_bad) > 64:
            Identity._route_bad.clear()
        Identity._route_bad[dh] = e[const.IDX_PT_ANNOUNCE]     # (not tried again)
        return False

    @staticmethod
    def recall(target_hash, from_identity_hash=False):
        if from_identity_hash:
            for dh in Identity.known_destinations:
                if target_hash == Identity.truncated_hash(Identity.known_destinations[dh][2]):
                    idata = Identity.known_destinations[dh]
                    identity = Identity(create_keys=False)
                    identity.load_public_key(idata[2])
                    identity.app_data = idata[3]
                    return identity
            return None
        else:
            if target_hash in Identity.known_destinations or Identity._from_route(target_hash):
                idata = Identity.known_destinations[target_hash]
                identity = Identity(create_keys=False)
                identity.load_public_key(idata[2])
                identity.app_data = idata[3]
                return identity
            # Check registered destinations
            from . import transport
            for dest in transport.Transport.destinations:
                if target_hash == dest.hash:
                    identity = Identity(create_keys=False)
                    identity.load_public_key(dest.identity.get_public_key())
                    identity.app_data = None
                    return identity
            return None

    @staticmethod
    def recall_app_data(destination_hash):
        if destination_hash in Identity.known_destinations or Identity._from_route(destination_hash):
            return Identity.known_destinations[destination_hash][3]
        return None

    @staticmethod
    def full_hash(data):
        return sha256(data)

    @staticmethod
    def truncated_hash(data):
        return Identity.full_hash(data)[:(Identity.TRUNCATED_HASHLENGTH // 8)]

    @staticmethod
    def get_random_hash():
        return Identity.truncated_hash(os.urandom(Identity.TRUNCATED_HASHLENGTH // 8))

    @staticmethod
    def current_ratchet_id(destination_hash):
        ratchet = Identity.get_ratchet(destination_hash)
        if ratchet is None:
            return None
        return Identity._get_ratchet_id(ratchet)

    @staticmethod
    def _get_ratchet_id(ratchet_pub_bytes):
        return Identity.full_hash(ratchet_pub_bytes)[:Identity.NAME_HASH_LENGTH // 8]

    @staticmethod
    def _ratchet_public_bytes(ratchet):
        return X25519PrivateKey.from_private_bytes(ratchet).public_key().public_bytes()

    @staticmethod
    def _generate_ratchet():
        ratchet_prv = X25519PrivateKey.generate()
        return ratchet_prv.private_bytes()

    @staticmethod
    def _remember_ratchet(destination_hash, ratchet):
        try:
            # Re-announces refresh the received time, like upstream.
            Identity.known_ratchets[destination_hash] = (ratchet, time.time())
        except Exception as e:
            log("Could not remember ratchet: " + str(e), LOG_ERROR)

    @staticmethod
    def get_ratchet(destination_hash):
        entry = Identity.known_ratchets.get(destination_hash)
        if entry:
            ratchet, received = entry
            if time.time() < received + const.RATCHET_EXPIRY:
                return ratchet
            del Identity.known_ratchets[destination_hash]
        return None

    @staticmethod
    def validate_announce(packet, only_validate_signature=False):
        try:
            keysize = Identity.KEYSIZE // 8
            ratchetsize = Identity.RATCHETSIZE // 8
            name_hash_len = Identity.NAME_HASH_LENGTH // 8
            sig_len = Identity.SIGLENGTH // 8
            destination_hash = packet.destination_hash

            public_key = packet.data[:keysize]

            if sl(LOG_DEBUG):
                log("Announce validate: data=" + str(len(packet.data)) + "B hdr=" + str(packet.header_type) + " ctx_flag=" + str(packet.context_flag) + " ctx=" + str(packet.context), LOG_DEBUG)

            base = keysize + name_hash_len + 10
            has_ratchet = packet.context_flag == const.FLAG_SET
            name_hash = packet.data[keysize:keysize + name_hash_len]
            random_hash = packet.data[keysize + name_hash_len:keysize + name_hash_len + 10]
            if has_ratchet:
                ratchet = packet.data[base:base + ratchetsize]
                signature = packet.data[base + ratchetsize:base + ratchetsize + sig_len]
                app_data = b""
                if len(packet.data) > base + ratchetsize + sig_len:
                    app_data = packet.data[base + ratchetsize + sig_len:]
            else:
                ratchet = b""
                signature = packet.data[base:base + sig_len]
                app_data = b""
                if len(packet.data) > base + sig_len:
                    app_data = packet.data[base + sig_len:]

            if sl(LOG_DEBUG):
                log("Announce fields: ratchet=" + str(len(ratchet)) + " sig=" + str(len(signature)) + " app=" + str(len(app_data)), LOG_DEBUG)

            if len(signature) != sig_len:
                if sl(LOG_DEBUG):
                    log("Announce rejected: bad sig length " + str(len(signature)) + " (expected " + str(sig_len) + ")", LOG_DEBUG)
                return False

            signed_data = destination_hash + public_key + name_hash + random_hash + ratchet + app_data

            if not len(packet.data) > keysize + name_hash_len + 10 + sig_len:
                app_data = None

            # Its stamp (urns/stamps.py): one SHA-256, before any signature.
            lr_fp = 0
            stamped = False
            if not only_validate_signature:
                from . import stamps
                x = Identity.stamp_ext(app_data)
                # The link cost it asks is read even when its stamp is lighter
                # than ours (1.0.0-beta.96): Reticulum 1.6.2 refuses a link request
                # below that cost, whatever the announce's stamp was worth.
                if x is not None:
                    lr_fp = x[1]
                if x is not None and stamps.ok(destination_hash + public_key + name_hash, x[0], stamps.DEST_COST_FP):
                    stamped = True
                if stamps.CLOSED[0] and not stamped:
                    stamps.refuse("announce", destination_hash, getattr(packet, "receiving_interface", None))
                    if sl(LOG_DEBUG):
                        log("Announce from " + destination_hash.hex()[:8] + " without a stamp: refused", LOG_DEBUG)
                    return False

            # Every announce is checked, from someone known too: its route, its
            # name, its ratchet and its costs are only as good as its signature
            # (1.0.0-beta.170). Skipped for the very one just checked, heard
            # again from a relay: same bytes, same answer.
            seen = None
            if not only_validate_signature:
                seen = Identity.full_hash(bytes([packet.context_flag]) + destination_hash + bytes(packet.data))
                if Identity.checked.get(destination_hash) == seen and destination_hash in Identity.known_destinations:
                    Identity.remember(packet.get_hash(), destination_hash, public_key, app_data, stamped)
                    return True

            announced_identity = Identity(create_keys=False)
            announced_identity.load_public_key(public_key)
            if sl(LOG_DEBUG):
                log("Announce identity loaded: hash=" + str(announced_identity.hexhash), LOG_DEBUG)

            sig_valid = announced_identity.validate(signature, signed_data)
            _gc_after_crypto()
            if sl(LOG_DEBUG):
                log("Announce sig_valid=" + str(sig_valid), LOG_DEBUG)

            # Fallback: if verification failed, try opposite ratchet assumption.
            # Some transport paths or older Reticulum versions may encode the
            # context_flag differently, causing ratchet field misalignment.
            if not sig_valid:
                alternate_layout = False
                if has_ratchet:
                    log("Ratchet path failed, retrying without ratchet", LOG_DEBUG)
                    ratchet = b""
                    signature = packet.data[base:base + sig_len]
                    app_data = b""
                    if len(packet.data) > base + sig_len:
                        app_data = packet.data[base + sig_len:]
                    alternate_layout = True
                elif len(packet.data) >= base + ratchetsize + sig_len:
                    log("No-ratchet path failed, retrying with ratchet", LOG_DEBUG)
                    ratchet = packet.data[base:base + ratchetsize]
                    signature = packet.data[base + ratchetsize:base + ratchetsize + sig_len]
                    app_data = b""
                    if len(packet.data) > base + ratchetsize + sig_len:
                        app_data = packet.data[base + ratchetsize + sig_len:]
                    alternate_layout = True
                if alternate_layout and len(signature) == sig_len:
                    signed_data = destination_hash + public_key + name_hash + random_hash + ratchet + app_data
                    sig_valid = announced_identity.validate(signature, signed_data)
                    _gc_after_crypto()
                    if sig_valid:
                        log("Announce verified with alternate layout", LOG_DEBUG)
                if not len(packet.data) > keysize + name_hash_len + 10 + sig_len:
                    app_data = None

            if announced_identity.pub is not None and sig_valid:
                if only_validate_signature:
                    return True

                hash_material = name_hash + announced_identity.hash
                expected_hash = Identity.full_hash(hash_material)[:const.TRUNCATED_HASHLENGTH // 8]

                if destination_hash == expected_hash:
                    if destination_hash in Identity.known_destinations:
                        if public_key != Identity.known_destinations[destination_hash][2]:
                            log("Announce public key mismatch - possible hash collision", LOG_ERROR)
                            return False

                    Identity.remember(packet.get_hash(), destination_hash, public_key, app_data, stamped)
                    Identity._note_link_cost(destination_hash, lr_fp)

                    if ratchet:
                        Identity._remember_ratchet(destination_hash, ratchet)
                    while len(Identity.checked) >= const.MAX_DESTINATIONS:
                        Identity.checked.pop(next(iter(Identity.checked)))
                    Identity.checked[destination_hash] = seen

                    return True
                else:
                    log("Invalid announce: destination mismatch", LOG_DEBUG)
                    return False
            else:
                log("Invalid announce: bad signature", LOG_DEBUG)
                return False

        except Exception as e:
            log("Error validating announce: " + str(e), LOG_ERROR)
            return False

    @staticmethod
    def save_known_destinations():
        """Persist known destinations to flash storage"""
        try:
            import json
            data = {}
            for dh in Identity.known_destinations:
                entry = Identity.known_destinations[dh]
                # Convert bytes keys and values to hex for JSON
                key_hex = dh.hex()
                data[key_hex] = [
                    entry[0],  # timestamp
                    entry[1].hex() if entry[1] else None,  # packet hash
                    entry[2].hex() if entry[2] else None,  # public key
                    entry[3].hex() if isinstance(entry[3], bytes) else None,  # app data
                    1 if len(entry) > 4 and entry[4] else 0,  # its announce was stamped (beta.94)
                ]
            with open(Identity.storagepath + "/known_destinations.json", "w") as f:
                json.dump(data, f)
            if sl(LOG_DEBUG):
                log("Saved " + str(len(data)) + " known destinations", LOG_DEBUG)
        except Exception as e:
            log("Error saving known destinations: " + str(e), LOG_ERROR)

    @staticmethod
    def load_known_destinations():
        """Load known destinations from flash storage"""
        try:
            import json
            with open(Identity.storagepath + "/known_destinations.json", "r") as f:
                data = json.load(f)
            for key_hex in data:
                entry = data[key_hex]
                dh = bytes.fromhex(key_hex)
                Identity.known_destinations[dh] = [
                    entry[0],
                    bytes.fromhex(entry[1]) if entry[1] else None,
                    bytes.fromhex(entry[2]) if entry[2] else None,
                    bytes.fromhex(entry[3]) if entry[3] else None,
                    bool(entry[4]) if len(entry) > 4 else False,
                ]
            # Trim a file written before the cap existed (or by a bigger
            # board) down to this board's cap, oldest first.
            kd = Identity.known_destinations
            if len(kd) > const.MAX_KNOWN_DESTINATIONS:
                by_age = sorted(kd, key=lambda k: kd[k][0])
                for k in by_age[:len(kd) - const.MAX_KNOWN_DESTINATIONS]:
                    del kd[k]
            if sl(LOG_VERBOSE):
                log("Loaded " + str(len(Identity.known_destinations)) + " known destinations", LOG_VERBOSE)
        except OSError:
            log("No known destinations file found", LOG_VERBOSE)
        except Exception as e:
            log("Error loading known destinations: " + str(e), LOG_ERROR)

    @staticmethod
    def persist_data():
        Identity.save_known_destinations()

    @staticmethod
    def from_bytes(prv_bytes):
        identity = Identity(create_keys=False)
        if identity.load_private_key(prv_bytes):
            return identity
        return None

    @staticmethod
    def from_file(path):
        identity = Identity(create_keys=False)
        if identity.load(path):
            return identity
        return None

    def __init__(self, create_keys=True):
        self.prv = None
        self.prv_bytes = None
        self.sig_prv = None
        self.sig_prv_bytes = None
        self.pub = None
        self.pub_bytes = None
        self.sig_pub = None
        self.sig_pub_bytes = None
        self.hash = None
        self.hexhash = None
        self.app_data = None

        if create_keys:
            self.create_keys()

    def create_keys(self):
        self.prv = X25519PrivateKey.generate()
        self.prv_bytes = self.prv.private_bytes()
        self.sig_prv = Ed25519PrivateKey.generate()
        self.sig_prv_bytes = self.sig_prv.private_bytes()
        self.pub = self.prv.public_key()
        self.pub_bytes = self.pub.public_bytes()
        self.sig_pub = self.sig_prv.public_key()
        self.sig_pub_bytes = self.sig_pub.public_bytes()
        self.update_hashes()
        if sl(LOG_VERBOSE):
            log("Identity keys created for " + self.hexhash, LOG_VERBOSE)

    def get_private_key(self):
        return self.prv_bytes + self.sig_prv_bytes

    def get_public_key(self):
        return self.pub_bytes + self.sig_pub_bytes

    def load_private_key(self, prv_bytes):
        try:
            half = Identity.KEYSIZE // 8 // 2
            self.prv_bytes = prv_bytes[:half]
            self.prv = X25519PrivateKey.from_private_bytes(self.prv_bytes)
            self.sig_prv_bytes = prv_bytes[half:]
            self.sig_prv = Ed25519PrivateKey.from_private_bytes(self.sig_prv_bytes)
            self.pub = self.prv.public_key()
            self.pub_bytes = self.pub.public_bytes()
            self.sig_pub = self.sig_prv.public_key()
            self.sig_pub_bytes = self.sig_pub.public_bytes()
            self.update_hashes()
            return True
        except Exception as e:
            log("Failed to load identity key: " + str(e), LOG_ERROR)
            return False

    def load_public_key(self, pub_bytes):
        try:
            half = Identity.KEYSIZE // 8 // 2
            self.pub_bytes = pub_bytes[:half]
            self.sig_pub_bytes = pub_bytes[half:]
            self.pub = X25519PublicKey.from_public_bytes(self.pub_bytes)
            self.sig_pub = Ed25519PublicKey.from_public_bytes(self.sig_pub_bytes)
            self.update_hashes()
        except Exception as e:
            log("Error loading public key: " + str(e), LOG_ERROR)

    def update_hashes(self):
        self.hash = Identity.truncated_hash(self.get_public_key())
        self.hexhash = self.hash.hex()

    def load(self, path):
        try:
            with open(path, "rb") as f:
                return self.load_private_key(f.read())
        except Exception as e:
            log("Error loading identity from " + str(path) + ": " + str(e), LOG_ERROR)
            return False

    def to_file(self, path):
        try:
            with open(path, "wb") as f:
                f.write(self.get_private_key())
            return True
        except Exception as e:
            log("Error saving identity to " + str(path) + ": " + str(e), LOG_ERROR)
            return False

    def get_salt(self):
        return self.hash

    def get_context(self):
        return None

    def encrypt(self, plaintext, ratchet=None):
        if self.pub is not None:
            ephemeral_key = X25519PrivateKey.generate()
            ephemeral_pub_bytes = ephemeral_key.public_key().public_bytes()
            _gc_after_crypto()

            if ratchet is not None:
                target_public_key = X25519PublicKey.from_public_bytes(ratchet)
            else:
                target_public_key = self.pub

            shared_key = ephemeral_key.exchange(target_public_key)
            _gc_after_crypto()
            derived_key = hkdf(
                length=Identity.DERIVED_KEY_LENGTH,
                derive_from=shared_key,
                salt=self.get_salt(),
                context=self.get_context(),
            )
            token = Token(derived_key)
            _gc_after_crypto()
            ciphertext = token.encrypt(plaintext)
            return ephemeral_pub_bytes + ciphertext
        else:
            raise KeyError("No public key for encryption")

    def _do_decrypt(self, shared_key, ciphertext):
        derived_key = hkdf(
            length=Identity.DERIVED_KEY_LENGTH,
            derive_from=shared_key,
            salt=self.get_salt(),
            context=self.get_context(),
        )
        token = Token(derived_key)
        return token.decrypt(ciphertext)

    def decrypt(self, ciphertext_token, ratchets=None, enforce_ratchets=False, ratchet_id_receiver=None):
        if self.prv is not None:
            if len(ciphertext_token) > Identity.KEYSIZE // 8 // 2:
                plaintext = None
                try:
                    half = Identity.KEYSIZE // 8 // 2
                    peer_pub_bytes = ciphertext_token[:half]
                    peer_pub = X25519PublicKey.from_public_bytes(peer_pub_bytes)
                    ciphertext = ciphertext_token[half:]

                    if ratchets:
                        for ratchet in ratchets:
                            try:
                                ratchet_prv = X25519PrivateKey.from_private_bytes(ratchet)
                                ratchet_id = Identity._get_ratchet_id(ratchet_prv.public_key().public_bytes())
                                shared_key = ratchet_prv.exchange(peer_pub)
                                plaintext = self._do_decrypt(shared_key, ciphertext)
                                if ratchet_id_receiver:
                                    ratchet_id_receiver.latest_ratchet_id = ratchet_id
                                break
                            except:
                                pass

                    if enforce_ratchets and plaintext is None:
                        if ratchet_id_receiver:
                            ratchet_id_receiver.latest_ratchet_id = None
                        return None

                    if plaintext is None:
                        shared_key = self.prv.exchange(peer_pub)
                        plaintext = self._do_decrypt(shared_key, ciphertext)
                        if ratchet_id_receiver:
                            ratchet_id_receiver.latest_ratchet_id = None

                except Exception as e:
                    if sl(LOG_DEBUG):
                        log("Decryption failed: " + str(e), LOG_DEBUG)
                    if ratchet_id_receiver:
                        ratchet_id_receiver.latest_ratchet_id = None

                return plaintext
            else:
                return None
        else:
            raise KeyError("No private key for decryption")

    def sign(self, message):
        if self.sig_prv is not None:
            return self.sig_prv.sign(message)
        else:
            raise KeyError("No private key for signing")

    def validate(self, signature, message):
        if self.sig_pub is not None:
            try:
                self.sig_pub.verify(signature, message)
                return True
            except Exception as e:
                if sl(LOG_DEBUG):
                    log("Ed25519 verify failed: " + str(e), LOG_DEBUG)
                return False
        else:
            raise KeyError("No public key for validation")

    def __str__(self):
        if self.hexhash:
            return "<" + self.hexhash + ">"
        return "<Identity:no-hash>"

// Project Stump -- voice.js: a recording made ready for the radio
// (1.0.0-beta.169). Loaded by the chat only when a voice note goes by LoRa.
// A small codec spends its few bits on whatever it hears, noise too: chosen
// by ear, blind, by Rodrigo (31 Dec 2026): with this, Codec 2 3200 went from
// 2 to 3 out of 5, and Opus at 6 kbit/s from 2 to 4, as good as at 8.
//   1. rumble out (below 100 Hz)
//   2. steady background noise down, by 14 dB at most
//   3. quiet and loud words brought closer
//   4. the silence at both ends cut: nothing to say, nothing to send
// In: Int16Array, mono, and its rate. Out: the same.
var VoicePrep = (function(){
  function fft(re, im, inv){
    var n=re.length, i, j=0, k, l, t;
    for(i=1;i<n;i++){ for(k=n>>1;j&k;k>>=1) j^=k; j^=k; if(i<j){ t=re[i];re[i]=re[j];re[j]=t;t=im[i];im[i]=im[j];im[j]=t; } }
    for(l=2;l<=n;l<<=1){ var a=(inv?2:-2)*Math.PI/l, wr=Math.cos(a), wi=Math.sin(a), h=l>>1;
      for(i=0;i<n;i+=l){ var cr=1, ci=0; for(j=0;j<h;j++){ var p=i+j, q=p+h, xr=re[q]*cr-im[q]*ci, xi=re[q]*ci+im[q]*cr;
        re[q]=re[p]-xr; im[q]=im[p]-xi; re[p]+=xr; im[p]+=xi; t=cr*wr-ci*wi; ci=cr*wi+ci*wr; cr=t; } } }
    if(inv) for(i=0;i<n;i++){ re[i]/=n; im[i]/=n; }
  }
  function highpass(x, f, rate){
    var w=2*Math.PI*f/rate, al=Math.sin(w)/1.4142, c=Math.cos(w), a0=1+al, b0=(1+c)/2/a0, b1=-(1+c)/a0, a1=-2*c/a0, a2=(1-al)/a0;
    var y=new Float32Array(x.length), x1=x[0],x2=x[0],y1=0,y2=0;
    for(var i=0;i<x.length;i++){ var v=b0*x[i]+b1*x1+b0*x2-a1*y1-a2*y2; x2=x1;x1=x[i];y2=y1;y1=v;y[i]=v; }
    return y;
  }
  function denoise(x, floorDb){
    var N=256, H=64, B=N/2+1, win=new Float32Array(N), i, k, f;
    for(i=0;i<N;i++) win[i]=Math.sqrt(0.5-0.5*Math.cos(2*Math.PI*i/N));
    var F=Math.ceil((x.length+N)/H), R=[], I=[], P=[];
    for(f=0;f<F;f++){ var re=new Float32Array(N), im=new Float32Array(N), s=f*H-N+H;
      for(i=0;i<N;i++) re[i]=(s+i>=0&&s+i<x.length?x[s+i]:0)*win[i];
      fft(re,im,false); R.push(re); I.push(im); var p=new Float32Array(B); for(k=0;k<B;k++) p[k]=re[k]*re[k]+im[k]*im[k]; P.push(p); }
    // The noise: in each band, what its quietest tenth of the note holds.
    var noise=new Float32Array(B);
    for(k=0;k<B;k++){ var c=[]; for(f=4;f<F-4;f++) c.push((P[f-1][k]+P[f][k]+P[f+1][k])/3); c.sort(function(a,b){return a-b;}); noise[k]=2.2*(c[Math.floor(c.length*0.1)]||0); }
    var lo=Math.pow(10,-floorDb/20), y=new Float32Array(x.length), nrm=new Float32Array(x.length), prev=new Float32Array(B).fill(1);
    for(f=0;f<F;f++){ var g=new Float32Array(B);
      for(k=0;k<B;k++){ var post=P[f][k]/(noise[k]+1e-9), pri=0.96*prev[k]*prev[k]*((f?P[f-1][k]:0)/(noise[k]+1e-9))+0.04*Math.max(post-1,0); g[k]=Math.max(lo, pri/(1+pri)); }
      prev=g; for(k=0;k<B;k++){ R[f][k]*=g[k]; I[f][k]*=g[k]; if(k&&k<N/2){ R[f][N-k]=R[f][k]; I[f][N-k]=-I[f][k]; } }
      fft(R[f],I[f],true); s=f*H-N+H;
      for(i=0;i<N;i++) if(s+i>=0&&s+i<x.length){ y[s+i]+=R[f][i]*win[i]; nrm[s+i]+=win[i]*win[i]; } }
    for(i=0;i<x.length;i++) y[i]/=nrm[i]||1;
    return y;
  }
  function level(x, rate, amount){
    var H=Math.round(rate*0.02), n=Math.ceil(x.length/H), e=new Float32Array(n), i, f, m=0;
    for(f=0;f<n;f++){ var s=0,c=0; for(i=f*H;i<Math.min(x.length,(f+1)*H);i++){ s+=x[i]*x[i]; c++; } e[f]=Math.sqrt(s/c); }
    var so=Array.from(e).sort(function(a,b){return a-b;}), loud=so[Math.floor(n*0.9)]||1e-6, gate=loud*0.05;
    var g=new Float32Array(n), env=loud;
    for(f=0;f<n;f++){ if(e[f]>gate) env+=(e[f]-env)*(e[f]>env?0.35:0.06); g[f]=Math.min(4, Math.max(0.4, Math.pow(loud/Math.max(env,gate), amount))); }
    var y=new Float32Array(x.length);
    for(i=0;i<x.length;i++){ var t=i/H-0.5, a=Math.max(0,Math.min(n-1,Math.floor(t))), b=Math.min(n-1,a+1), u=Math.max(0,Math.min(1,t-a)); y[i]=x[i]*(g[a]*(1-u)+g[b]*u); }
    return {y:y, env:e, loud:loud, H:H, n:n};
  }
  function run(pcm, rate){
    var x=new Float32Array(pcm.length), i;
    for(i=0;i<x.length;i++) x[i]=pcm[i]/32768;
    x=highpass(x,100,rate);
    x=denoise(x,14);
    var L=level(x,rate,0.6), a=0, b=L.n-1;
    while(a<b&&L.env[a]<L.loud*0.06) a++; while(b>a&&L.env[b]<L.loud*0.06) b--; a=Math.max(0,a-6); b=Math.min(L.n-1,b+8);
    if((b-a+1)*L.H<0.7*rate){ a=0; b=L.n-1; }        // (a quick "yes": a note has 0.6 s at least)
    var y=L.y.subarray(a*L.H, Math.min(x.length,(b+1)*L.H)), pk=0; for(i=0;i<y.length;i++) pk=Math.max(pk,Math.abs(y[i]));
    var g=pk>0?Math.min(8,0.8/pk):1, out=new Int16Array(y.length);
    for(i=0;i<y.length;i++) out[i]=Math.round(Math.max(-1,Math.min(1,y[i]*g))*32767);
    return out;
  }
  return {run:run};
})();
if(typeof module!=='undefined') module.exports=VoicePrep;

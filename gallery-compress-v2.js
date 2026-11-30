(function(){
'use strict';
const LIMIT=25*1024*1024;
function format(){if(typeof MediaRecorder==='undefined')return null;return ['video/mp4;codecs=avc1.42001E,mp4a.40.2','video/mp4'].find(x=>MediaRecorder.isTypeSupported(x))||null;}
function supported(){return !!format()&&typeof AudioContext!=='undefined'&&typeof HTMLCanvasElement.prototype.captureStream==='function';}
async function compress(file,signal,onProgress=()=>{}){
 if(!supported())throw Error('このブラウザはMP4圧縮に対応していません');
 const video=document.createElement('video'),url=URL.createObjectURL(file),audio=new AudioContext();
 let stream,recorder,frame,timeout;
 try{
  video.playsInline=true;video.preload='auto';video.src=url;
  await audio.resume();
  await new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('読み込み時間超過')),15000);video.onloadedmetadata=()=>{clearTimeout(timer);resolve();};video.onerror=()=>{clearTimeout(timer);reject(Error('動画読み込み失敗'));};});
  if(signal.aborted)throw Error('中止しました');
  if(!Number.isFinite(video.duration)||video.duration<=0||video.duration>180||!video.videoWidth)throw Error('3分以内の動画を選択してください');
  const canvas=document.createElement('canvas'),ratio=Math.min(1,960/Math.max(video.videoWidth,video.videoHeight));
  canvas.width=Math.max(2,Math.floor(video.videoWidth*ratio/2)*2);canvas.height=Math.max(2,Math.floor(video.videoHeight*ratio/2)*2);
  const ctx=canvas.getContext('2d');if(!ctx)throw Error('映像処理不可');
  const source=audio.createMediaElementSource(video),dest=audio.createMediaStreamDestination();source.connect(dest);
  stream=canvas.captureStream(24);dest.stream.getAudioTracks().forEach(t=>stream.addTrack(t));
  const bits=Math.min(1500000,Math.floor(22*1024*1024*8/video.duration)-96000);
  if(bits<150000)throw Error('動画を短くしてください');
  recorder=new MediaRecorder(stream,{mimeType:format(),videoBitsPerSecond:bits,audioBitsPerSecond:96000});
  const chunks=[];let total=0;
  const result=new Promise((resolve,reject)=>{
    const fail=message=>{reject(Error(message));if(recorder.state!=='inactive')recorder.stop();};
    recorder.ondataavailable=e=>{if(e.data.size){total+=e.data.size;chunks.push(e.data);if(total>LIMIT)fail('25MBを超えました。動画を短くしてください');}};
    recorder.onerror=()=>fail('圧縮失敗');
    recorder.onstop=()=>resolve(new Blob(chunks,{type:'video/mp4'}));
    video.onended=()=>{if(recorder.state!=='inactive')recorder.stop();};
    signal.addEventListener('abort',()=>fail('中止しました'),{once:true});
    timeout=setTimeout(()=>fail('処理時間超過'),(video.duration+30)*1000);
  });
  result.catch(()=>{});
  const draw=()=>{if(video.readyState>=2)ctx.drawImage(video,0,0,canvas.width,canvas.height);onProgress(Math.min(99,Math.floor(video.currentTime/video.duration*100)));if(!video.ended&&!signal.aborted)frame=requestAnimationFrame(draw);};
  recorder.start(1000);await video.play();draw();
  const blob=await result;if(signal.aborted||!blob.size||blob.size>LIMIT)throw Error('圧縮結果が無効です');
  const probe=document.createElement('video'),out=URL.createObjectURL(blob);
  try{await new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('出力確認失敗')),10000);probe.onloadedmetadata=()=>{clearTimeout(timer);if(!probe.videoWidth||Math.abs(probe.duration-video.duration)>2)reject(Error('出力の長さが不一致'));else resolve();};probe.onerror=()=>{clearTimeout(timer);reject(Error('出力再生不可'));};probe.src=out;});}finally{URL.revokeObjectURL(out);}
  onProgress(100);return new File([blob],file.name.replace(/\.[^.]+$/,'')+'-web.mp4',{type:'video/mp4'});
 }finally{clearTimeout(timeout);cancelAnimationFrame(frame);video.pause();if(recorder&&recorder.state!=='inactive')recorder.stop();stream?.getTracks().forEach(t=>t.stop());await audio.close().catch(()=>{});URL.revokeObjectURL(url);}
}
window.GalleryCompressV2={supported,compress};
})();
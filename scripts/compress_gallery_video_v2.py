"""Offline gallery MP4 preparation; preserve audio, strip metadata, enforce 25 MiB."""
import argparse, json, subprocess, tempfile
from pathlib import Path
LIMIT=25*1024*1024

def compress(source, destination, ffmpeg='ffmpeg'):
    source=Path(source).resolve()
    destination=Path(destination).resolve()
    if not source.is_file() or source==destination or destination.exists() or destination.suffix.lower()!='.mp4':
        raise ValueError('Use an existing input and a new MP4 destination')
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        output=Path(tmp)/'video.mp4'
        for width,crf in [(1280,25),(960,29),(640,33)]:
            subprocess.run([ffmpeg,'-nostdin','-hide_banner','-loglevel','error','-y','-i',str(source),'-map','0:v:0','-map','0:a:0?','-map_metadata','-1','-map_chapters','-1','-vf',f"scale=w='min({width},iw)':h=-2",'-c:v','libx264','-preset','fast','-crf',str(crf),'-pix_fmt','yuv420p','-c:a','aac','-b:a','96k','-movflags','+faststart',str(output)],check=True,timeout=600)
            if 0<output.stat().st_size<=LIMIT:
                output.replace(destination)
                return dict(bytes=destination.stat().st_size,width_limit=width,crf=crf)
        raise ValueError('Still exceeds 25 MiB; trim the video before retrying')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source')
    p.add_argument('destination')
    p.add_argument('--ffmpeg',default='ffmpeg')
    a=p.parse_args()
    print(json.dumps(compress(a.source,a.destination,a.ffmpeg)))

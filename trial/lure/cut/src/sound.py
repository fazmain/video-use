"""The song from its first sample to its last, untouched; under the opening only, the real ice of A005. Nothing else."""
from core import *
import librosa
def wav(p,a=None,d=None):
    r=subprocess.run(['ffmpeg','-nostdin','-v','error']+(['-ss',str(a),'-t',str(d)] if d else [])+['-i',p,'-f','f32le','-ac','2','-ar','48000','-'],capture_output=True).stdout; return np.frombuffer(r,np.float32).reshape(-1,2).copy()
def make(out):
    n=148*48000; s=wav(ROOT+'music/song.wav'); s=np.pad(s,((0,max(0,n-len(s))),(0,0)))[:n]; ice=wav(ROOT+'clips/A005.mp4',ICE_IN,11.2); t=np.arange(len(ice))/48000
    env=sm(t,0,.05)*(1-sm(t,7.2,10.38)); ice=ice-ice.mean(0); ice*=ICE_GAIN*env[:,None]; m=s.copy(); m[:len(ice)]+=ice[:n]; pk=np.abs(m).max(); lim=10**(-1.3/20)
    if pk>lim: m*=lim/pk
    subprocess.run(['ffmpeg','-y','-nostdin','-v','error','-f','f32le','-ac','2','-ar','48000','-i','-','-c:a','pcm_s24le',out],input=m.astype(np.float32).tobytes(),check=True); return s,ice,m
# from 44.27: a creak at 45.69 in the clip then falls on 1.42, where the crack opens
ICE_IN,ICE_GAIN=float(os.environ.get('ICE_IN','44.27')),float(os.environ.get('ICE_GAIN','.3'))
if __name__=='__main__':
    s,i,m=make(CACHE+'sound.wav'); db=lambda x:20*np.log10(np.sqrt((x**2).mean())+1e-9)
    for a in range(0,12): print(a,'song',round(db(s[a*48000:(a+1)*48000]),1),'ice',round(db(i[a*48000:(a+1)*48000]),1) if (a+1)*48000<=len(i) else '')
    print('peak dB',20*np.log10(np.abs(m).max()))

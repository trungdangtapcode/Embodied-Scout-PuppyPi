"""Actual upstream encoders on recorded Gazebo; not live network latency."""
import fractions,hashlib,json,time
from pathlib import Path
import av,numpy as np
from aiortc.codecs import get_encoder,get_decoder,depayload
from aiortc.jitterbuffer import JitterFrame
from aiortc.rtcrtpparameters import RTCRtpCodecParameters

root=Path('runs/webrtc-research-2026-11-03');result={
 'scope':'60 recorded real Gazebo frames; 960x720; playback PTS; original aiortc encoders and decoders; CPU; no network measurement',
 'input_sha256':hashlib.sha256((root/'gazebo-replay.avi').read_bytes()).hexdigest(), 'codecs':{}}
for name in ['VP8','H264']:
 codec=RTCRtpCodecParameters(mimeType='video/'+name,clockRate=90000,payloadType=100)
 enc=get_encoder(codec);dec=get_decoder(codec);rows=[]
 with av.open(str(root/'gazebo-replay.avi')) as container:
  for ordinal,frame in enumerate(container.decode(video=0)):
   # One explicit replay timestamp; never present it as the original capture clock.
   frame.pts=ordinal*18000;frame.time_base=fractions.Fraction(1,90000)
   source=frame.to_ndarray(format='rgb24')
   start=time.perf_counter();payloads,stamp=enc.encode(frame,force_keyframe=ordinal==0);ms=(time.perf_counter()-start)*1000
   decoded=dec.decode(JitterFrame(data=b''.join(depayload(codec,p) for p in payloads),timestamp=stamp)) if payloads else []
   row={'ordinal':ordinal,'encode_ms':ms,'rtp_payload_bytes':sum(map(len,payloads)),'payloads':len(payloads),'decoded_frames':len(decoded)}
   if decoded:
    pixels=decoded[0].to_ndarray(format='rgb24');row['rgb_component_difference_fraction']=float(np.mean(source!=pixels));row['rgb_mean_absolute_error']=float(np.mean(np.abs(source.astype(np.int16)-pixels.astype(np.int16))))
   rows.append(row)
 result['codecs'][name]={'frames':rows,'encode_ms_quantiles':dict(zip(['p50','p95','max'],np.percentile([r['encode_ms'] for r in rows],[50,95,100]).tolist())), 'encoded_payload_total_bytes':sum(r['rtp_payload_bytes'] for r in rows),'note':'No RTP/SRTP/IP overhead included; static scene only; quality not qualified.'}
(root/'codec-probe.json').write_text(json.dumps(result,indent=2)+'\n')
for name,v in result['codecs'].items():print(name,v['encode_ms_quantiles'],v['encoded_payload_total_bytes'],v['frames'][0]['rgb_component_difference_fraction'])

import pygame, random, math, struct, wave, io

def _make_sound(samples):
    """Convert list of floats [-1,1] at 44100 Hz → pygame.Sound."""
    arr = bytearray()
    for s in samples:
        v = max(-1.0, min(1.0, s))
        arr += struct.pack('<h', int(v * 32767))
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(44100)
        wf.writeframes(bytes(arr))
    buf.seek(0)
    return pygame.mixer.Sound(buf)

def build_sounds():
    SR = 44100
    sounds = {}

    def _jump():
        dur = 0.12
        n = int(SR * dur)
        return [math.sin(2*math.pi * (300 + 900*i/n) * i/SR) * (1 - i/n) for i in range(n)]
    sounds['jump'] = _make_sound(_jump())

    def _djump():
        dur = 0.10
        n = int(SR * dur)
        return [math.sin(2*math.pi * (600 + 600*i/n) * i/SR) * (1 - i/n) for i in range(n)]
    sounds['djump'] = _make_sound(_djump())

    def _coin():
        dur = 0.18
        n = int(SR * dur)
        return [(math.sin(2*math.pi*1200*i/SR)*0.6 +
                 math.sin(2*math.pi*1800*i/SR)*0.4) * math.exp(-8*i/n) for i in range(n)]
    sounds['coin'] = _make_sound(_coin())

    def _death():
        dur = 0.5
        n = int(SR * dur)
        out = []
        for i in range(n):
            freq = 400 * math.exp(-4*i/n)
            noise = random.uniform(-1, 1) * 0.3
            tone  = math.sin(2*math.pi*freq*i/SR) * 0.7
            env   = math.exp(-5*i/n)
            out.append((tone + noise) * env)
        return out
    sounds['death'] = _make_sound(_death())

    def _shield():
        dur = 0.25
        n = int(SR * dur)
        return [math.sin(2*math.pi*(200 + 1400*i/n)*i/SR) * (1 - 0.5*i/n) for i in range(n)]
    sounds['shield'] = _make_sound(_shield())

    def _slowmo():
        dur = 0.3
        n = int(SR * dur)
        return [(math.sin(2*math.pi*300*i/SR)*0.5 +
                 math.sin(2*math.pi*375*i/SR)*0.3 +
                 math.sin(2*math.pi*450*i/SR)*0.2) * math.exp(-4*i/n) for i in range(n)]
    sounds['slowmo'] = _make_sound(_slowmo())

    def _land():
        dur = 0.08
        n = int(SR * dur)
        return [random.uniform(-1,1)*math.exp(-30*i/n)*0.6 for i in range(n)]
    sounds['land'] = _make_sound(_land())

    def _tick():
        dur = 0.05
        n = int(SR * dur)
        return [math.sin(2*math.pi*800*i/SR)*math.exp(-20*i/n) for i in range(n)]
    sounds['tick'] = _make_sound(_tick())

    volumes = {'jump':0.4,'djump':0.35,'coin':0.55,'death':0.6,
               'shield':0.5,'slowmo':0.5,'land':0.25,'tick':0.3}
    for k, v in volumes.items():
        sounds[k].set_volume(v)
    return sounds
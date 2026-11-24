from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from config import PREF, vlc


class QtEngine(QObject):
    positionChanged = Signal(int); durationChanged = Signal(int)
    mediaStatusChanged = Signal(object); playbackStateChanged = Signal(object); errorOccurred = Signal(object, str)
    def __init__(self):
        super().__init__()
        self.mp = QMediaPlayer(); self.out = QAudioOutput(); self.mp.setAudioOutput(self.out)
        self.mp.positionChanged.connect(lambda v: self.positionChanged.emit(int(v)))
        self.mp.durationChanged.connect(lambda v: self.durationChanged.emit(int(v)))
        self.mp.mediaStatusChanged.connect(lambda s: self.mediaStatusChanged.emit(s))
        self.mp.playbackStateChanged.connect(lambda s: self.playbackStateChanged.emit(s))
        self.mp.errorOccurred.connect(lambda e, m: self.errorOccurred.emit(e, m))
        self.audio = self.out
    def setSource(self, url): self.mp.setSource(url)
    def play(self): self.mp.play()
    def pause(self): self.mp.pause()
    def stop(self): self.mp.stop()
    def position(self): return int(self.mp.position())
    def duration(self): return int(self.mp.duration())
    def setPosition(self, ms): self.mp.setPosition(int(ms))
    def playbackState(self): return self.mp.playbackState()
    def set_eq(self, bands, preamp=0.0): pass


class VlcEngine(QObject):
    positionChanged = Signal(int); durationChanged = Signal(int)
    mediaStatusChanged = Signal(object); playbackStateChanged = Signal(object); errorOccurred = Signal(object, str)
    class _Vol:
        def __init__(self, o): self.o = o
        def setVolume(self, v): self.o._vol = v; self.o.mp.audio_set_volume(int(v * 100))
    def __init__(self):
        super().__init__()
        opts = ["--no-video", "--quiet"]
        if PREF.get("normalize"): opts += ["--audio-filter=normvol", "--norm-buff-size=20", "--norm-max-level=2.0"]
        self.inst = vlc.Instance(*opts); self.mp = self.inst.media_player_new()
        self.eq = vlc.AudioEqualizer(); self.mp.set_equalizer(self.eq)
        self._vol, self._dur, self._ended, self._err = .6, 0, False, False
        self._st = QMediaPlayer.PlaybackState.StoppedState; self.audio = VlcEngine._Vol(self)
        self.timer = QTimer(self); self.timer.setInterval(200); self.timer.timeout.connect(self._tick); self.timer.start()
    def _set(self, st):
        if st != self._st: self._st = st; self.playbackStateChanged.emit(st)
    def setSource(self, url):
        self.mp.stop()
        if url.isLocalFile(): self.mp.set_media(self.inst.media_new(url.toLocalFile()))
        else: self.mp.set_media(self.inst.media_new(url.toString(QUrl.FullyEncoded)))
        self._dur, self._ended, self._err = 0, False, False
    def play(self):
        self.mp.play(); self.mp.audio_set_volume(int(self._vol * 100)); self._set(QMediaPlayer.PlaybackState.PlayingState)
    def pause(self): self.mp.set_pause(1); self._set(QMediaPlayer.PlaybackState.PausedState)
    def stop(self): self.mp.stop(); self._set(QMediaPlayer.PlaybackState.StoppedState)
    def position(self): return int(max(0, self.mp.get_time()))
    def duration(self): return int(max(0, self.mp.get_length()))
    def setPosition(self, ms): self.mp.set_time(int(ms))
    def playbackState(self): return self._st
    def set_eq(self, bands, preamp=0.0):
        self.eq.set_preamp(float(preamp))
        for i, g in enumerate(bands[:10]): self.eq.set_amp_at_index(float(g), i)
        self.mp.set_equalizer(self.eq)
    def _tick(self):
        st = self.mp.get_state()
        if st == vlc.State.Ended and not self._ended:
            self._ended = True; self._set(QMediaPlayer.PlaybackState.StoppedState)
            self.mediaStatusChanged.emit(QMediaPlayer.MediaStatus.EndOfMedia); return
        if st == vlc.State.Error and not self._err:
            self._err = True; self.errorOccurred.emit(QMediaPlayer.Error.ResourceError, "VLC"); return
        d = int(self.mp.get_length())
        if d > 0 and d != self._dur: self._dur = d; self.durationChanged.emit(d)
        if st == vlc.State.Playing: self.positionChanged.emit(int(max(0, self.mp.get_time())))


class PlayerRouter(QObject):

    positionChanged = Signal(int); durationChanged = Signal(int)
    mediaStatusChanged = Signal(object); playbackStateChanged = Signal(object); errorOccurred = Signal(object, str)
    def __init__(self):
        super().__init__()
        self.qt = QtEngine(); self.vlc = None; self.vlc_error = ""
        if not vlc: self.vlc_error = "не найден пакет python-vlc или сам VLC"
        elif PREF.get("use_vlc", True):
            try: self.vlc = VlcEngine()
            except Exception as e: self.vlc_error = str(e)[:120]; self.vlc = None
        self.active = "qt"; self.cur_url = None; self._vol = .6; self._wired = {}
        self._wire("qt")
    def _wire(self, name):
        if name in self._wired: return
        eng = self.eng(name)
        eng.positionChanged.connect(lambda v: self.positionChanged.emit(int(v)))
        eng.durationChanged.connect(lambda v: self.durationChanged.emit(int(v)))
        eng.mediaStatusChanged.connect(lambda s: self.mediaStatusChanged.emit(s))
        eng.playbackStateChanged.connect(lambda s: self.playbackStateChanged.emit(s))
        eng.errorOccurred.connect(lambda e, m: self.errorOccurred.emit(e, m))
        self._wired[name] = True
    def eng(self, name=None): return self.vlc if (name or self.active) == "vlc" and self.vlc else self.qt
    @property
    def audio(self): return self.eng().audio
    @property
    def has_vlc(self): return self.vlc is not None
    def _switch(self, name):
        if name == self.active: return
        self.eng(self.active).stop(); self.active = name; self._wire(name)
    def play_url(self, url, kind, start_vol=None):
        eng = "vlc" if self.vlc else "qt"
        self._switch(eng); self.cur_url = url.toString(QUrl.FullyEncoded)
        self.eng().audio.setVolume(self._vol if start_vol is None else start_vol)
        self.eng().setSource(url); self.eng().play()
    def play(self): self.eng().play()
    def pause(self): self.eng().pause()
    def stop(self): self.eng().stop()
    def position(self): return int(self.eng().position())
    def duration(self): return int(self.eng().duration())
    def setPosition(self, ms): self.eng().setPosition(ms)
    def playbackState(self): return self.eng().playbackState()
    def setVolume(self, v): self._vol = v; self.eng().audio.setVolume(v)
    def set_eq(self, bands, preamp=0.0):
        if self.vlc: self.vlc.set_eq(bands, preamp)


EQ_FREQS = ["60", "170", "310", "600", "1к", "3к", "6к", "12к", "14к", "16к"]
EQ_PRESETS = {"Плоский": [0] * 10, "Бас": [6, 5, 4, 2, 0, 0, 0, 0, 0, 0], "Вокал": [-2, -1, 0, 2, 4, 4, 3, 1, 0, -1],
              "Рок": [5, 4, 2, -1, -2, -1, 2, 4, 5, 5], "Поп": [-1, 1, 3, 4, 3, 0, -1, -1, 1, 1],
              "Электроника": [5, 4, 1, 0, -2, 2, 1, 3, 5, 5], "Классика": [0, 0, 0, 0, 0, 0, -3, -3, -3, -4],
              "Тихая ночь": [2, 2, 1, 0, 0, 0, -1, -3, -4, -5]}

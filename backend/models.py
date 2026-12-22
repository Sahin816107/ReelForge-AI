from pydantic import BaseModel, Field, model_validator, ConfigDict
from typing import Literal, Annotated


class Base(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, str_max_length=2048)


Color = Annotated[str, Field(pattern=r"^#[a-fA-F0-9]{6}$")]
Id = Annotated[str, Field(pattern=r"^(?:[a-f0-9]{32})?$")]


class Style(Base):
    template: int = Field(0, ge=0, lt=16)
    font: str = Field("DejaVu Sans", pattern=r"^[\w -]{1,60}$")
    fontFile: Id = ""
    color: Color = "#ffffff"
    accent: Color = "#c5ff32"
    bg: Color = "#19152a"
    box: bool = False
    shadow: int = Field(2, ge=0, le=12)
    outline: int = Field(3, ge=0, le=14)
    size: int = Field(56, ge=12, le=156)
    x: float = Field(50, ge=0, le=100)
    y: float = Field(73, ge=0, le=100)
    animation: Literal["still", "pop", "karaoke", "words"] = "karaoke"
    upper: bool = False
    keyword: str = ""


class Kit(Base):
    name: str = Field("New brand", min_length=1, max_length=70)
    logo: Id = ""
    intro: Id = ""
    outro: Id = ""
    style: Style = Style()
    watermark: bool = True
    transition: Literal["cut", "fade", "white"] = "cut"


class Options(Base):
    duration: float = Field(0, ge=0, le=600)
    count: int = Field(0, ge=0, le=20)
    ratio: str = Field("9:16", pattern=r"^\d{1,4}:\d{1,4}$")
    layout: Literal["track", "manual", "blur", "split", "gaming"] = "track"
    lang: str = Field("auto", pattern="^(auto|off|[a-z]{2,3})$")
    category: str = Field("Auto", max_length=48)
    kit: Id = ""
    silence: bool = False
    fillers: bool = False
    full: bool = False
    template: int = Field(0, ge=0, lt=16)

    @model_validator(mode="after")
    def valid(self):
        w, h = map(int, self.ratio.split(":"))
        if not h or not 0.4 <= w / h <= 2.5:
            raise ValueError("Aspect ratio must be between 0.4 and 2.5")
        return self


class Upload(Options):
    filename: str = Field(min_length=1, max_length=255)
    fingerprint: str = Field("", max_length=160)
    size: int = Field(ge=1)


class Part(Base):
    a: float = Field(ge=0)
    b: float = Field(gt=0)
    source: Id = ""

    @model_validator(mode="after")
    def order(self):
        if self.b - self.a < 0.04:
            raise ValueError("Each section must be at least 0.04 s")
        return self


class Cue(Part):
    text: str = Field(max_length=600)
    words: list[tuple[float, float, str]] = Field([], max_length=150)


class Key(Base):
    t: float = Field(ge=0)
    x: float = Field(ge=0, le=100)
    y: float = Field(50, ge=0, le=100)


Percent = Annotated[float, Field(ge=0, le=100)]


class Edit(Options):
    title: str = Field(min_length=1, max_length=200)
    parts: list[Part] = Field(min_length=1, max_length=120)
    cues: list[Cue] = Field([], max_length=20000)
    style: Style = Style()
    captions: bool = True
    overlay: str = Field("", max_length=400)
    textY: Percent = 20
    textX: Percent = 50
    textFrom: float = Field(0, ge=0)
    textTo: float = Field(0, ge=0)
    textColor: Color = "#ffffff"
    logo: Id = ""
    logoX: Percent = 82
    logoY: Percent = 7
    logoSize: float = Field(14, ge=3, le=90)
    music: Id = ""
    musicVolume: float = Field(0.2, ge=0, le=2)
    volume: float = Field(1, ge=0, le=4)
    duck: bool = False
    enhance: bool = False
    denoise: bool = False
    normalize: bool = False
    fade: float = Field(0, ge=0, le=5)
    transition: Literal["cut", "fade", "white"] = "cut"
    rotate: Literal[0, 90, 180, 270] = 0
    zoom: float = Field(1, ge=1, le=3)
    autoZoom: bool = False
    speed: float = Field(1, ge=0.5, le=2)
    x: Percent = 50
    y: Percent = 50
    keys: list[Key] = Field([], max_length=120)
    brightness: float = Field(0, ge=-0.5, le=0.5)
    contrast: float = Field(1, ge=0.2, le=2)
    saturation: float = Field(1, ge=0, le=3)
    autoColor: bool = False
    social: dict[str, str] = Field({}, max_length=16)
    revision: int = 0


class Render(Base):
    resolution: Literal[480, 720, 1080, 1440, 2160] = 1080
    fps: Literal[24, 25, 30, 50, 60] = 30
    codec: Literal["H264", "HEVC", "VP9"] = "H264"
    bitrate: float = Field(0, ge=0, le=150)
    quality: Literal["Draft", "Balanced", "High"] = "Balanced"


class Batch(Render):
    ids: list[Id] = Field(min_length=1, max_length=30)


import asyncio
import re
import requests
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import edge_tts
from moviepy.editor import (
    ImageClip, AudioFileClip, concatenate_videoclips, vfx
)

OUTPUT = Path("output")
OUTPUT.mkdir(exist_ok=True)

WIDTH, HEIGHT = 1080, 1920
VOICE = "es-ES-AlvaroNeural"

def get_font(size, bold=False):
    path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    return ImageFont.truetype(path, size)

def find_image(query, number):
    try:
        url = "https://commons.wikimedia.org/w/api.php"
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": query + " football",
            "gsrnamespace": 6,
            "gsrlimit": 5,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": 1400,
            "format": "json"
        }

        response = requests.get(
            url, params=params, timeout=20,
            headers={"User-Agent": "FutbolAlMinuto/1.0"}
        )
        pages = response.json().get("query", {}).get("pages", {})

        for page in pages.values():
            info = page.get("imageinfo", [{}])[0]
            image_url = info.get("thumburl")

            if image_url:
                data = requests.get(image_url, timeout=30)
                if data.status_code == 200:
                    path = OUTPUT / f"foto_{number}.jpg"
                    path.write_bytes(data.content)
                    return path

    except Exception as error:
        print("Imagen no encontrada:", error)

    return None

def make_scene(text, number):
    query = " ".join(text.split()[:7])
    photo = find_image(query, number)

    if photo:
        image = Image.open(photo).convert("RGB")
        image = ImageOps.fit(image, (WIDTH, HEIGHT))
    else:
        image = Image.new("RGB", (WIDTH, HEIGHT), "#101827")

    draw = ImageDraw.Draw(image, "RGBA")

    draw.rectangle(
        (0, 0, WIDTH, 250),
        fill=(5, 10, 20, 220)
    )

    draw.rectangle(
        (0, 1400, WIDTH, HEIGHT),
        fill=(5, 10, 20, 230)
    )

    draw.text(
        (65, 65),
        "FÚTBOL AL MINUTO",
        font=get_font(65, True),
        fill="white"
    )

    draw.text(
        (65, 155),
        "ÚLTIMA HORA",
        font=get_font(42, True),
        fill="#ffcc00"
    )

    words = text.split()
    lines = []
    current = ""

    for word in words:
        test = (current + " " + word).strip()

        if draw.textbbox((0, 0), test, font=get_font(46, True))[2] > 940:
            if current:
                lines.append(current)
            current = word
        else:
            current = test

    if current:
        lines.append(current)

    y = 1480

    for line in lines[:6]:
        draw.text(
            (65, y),
            line,
            font=get_font(46, True),
            fill="white",
            stroke_width=2,
            stroke_fill="#101827"
        )
        y += 65

    path = OUTPUT / f"escena_{number}.jpg"
    image.save(path, quality=95)

    return path

async def make_audio(text, video_number, scene_number):
    path = OUTPUT / f"voz_{video_number}_{scene_number}.mp3"

    communicate = edge_tts.Communicate(
        text,
        VOICE,
        rate="-2%",
        pitch="+0Hz"
    )

    await communicate.save(str(path))
    return path

def create_video(number):
    script_file = OUTPUT / f"guion_{number}.txt"

    if not script_file.exists():
        print("No existe:", script_file)
        return

    text = script_file.read_text(encoding="utf-8")

    paragraphs = [
        re.sub(r"\s+", " ", p).strip()
        for p in text.split("\n\n")
        if len(p.strip()) > 25
    ]

    clips = []
    audios = []

    for i, paragraph in enumerate(paragraphs, 1):
        audio_path = asyncio.run(
            make_audio(paragraph, number, i)
        )

        image_path = make_scene(
            paragraph, f"{number}_{i}"
        )

        audio = AudioFileClip(str(audio_path))
        audios.append(audio)

        duration = audio.duration

        clip = ImageClip(str(image_path)).set_duration(duration)

        # Zoom progresivo estilo cámara
        clip = clip.resize(
            lambda t: 1.0 + 0.08 * (t / duration)
        )

        clip = clip.crop(
            x_center=WIDTH / 2,
            y_center=HEIGHT / 2,
            width=WIDTH,
            height=HEIGHT
        )

        clip = clip.set_audio(audio)

        # Transiciones suaves
        clip = clip.fx(vfx.fadein, 0.35)
        clip = clip.fx(vfx.fadeout, 0.35)

        clips.append(clip)

    if not clips:
        return

    final = concatenate_videoclips(
        clips,
        method="compose"
    )

    output_file = OUTPUT / f"video_{number}.mp4"

    final.write_videofile(
        str(output_file),
        fps=30,
        codec="libx264",
        audio_codec="aac",
        preset="medium",
        threads=2
    )

    final.close()

    for clip in clips:
        clip.close()

    for audio in audios:
        audio.close()

    print("Video creado:", output_file)

if __name__ == "__main__":
    for i in range(1, 4):
        create_video(i)

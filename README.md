# vidgen

automated pipeline for generating short videos with AI. uses openai for scripts, runway/pika for video gen, elevenlabs for voice.

## setup

```bash
pip install -r requirements.txt
cp config.example.yaml config.yaml
# add your api keys to config.yaml
```

needs ffmpeg installed.

## usage

```bash
python main.py
```

or in python:
```python
from main import AnimalVideoPipeline
pipeline = AnimalVideoPipeline()
await pipeline.generate_single_video("cats")
```

## what it does

1. generates script/facts with gpt
2. creates video clips via runway
3. adds tts narration
4. stitches everything with ffmpeg
5. generates thumbnail
6. (optionally) publishes to youtube/tiktok

## config

all api keys go in `config.yaml` (see example file). main settings:
- video duration target
- which tts voice to use
- output quality

## notes

runway api can be slow and expensive. there's retry logic but sometimes it just times out. pika is faster but lower quality imo.

the publisher module is half-baked, i mostly just download the final videos manually.

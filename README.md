# AI Beginner Roadmap Generator

A simple Flask app that helps beginners explore an AI learning roadmap and discover beginner-friendly YouTube tutorial channels.

## Features
- User registration and login
- Beginner-friendly AI roadmap generation
- YouTube tutorial suggestions
- Works locally and can be deployed to Railway

## Run locally
```bash
pip install -r requirements.txt
python app.py
```

## Deploy on Railway
1. Connect this GitHub repository to Railway.
2. Set the build command to `pip install -r requirements.txt`.
3. Set the start command to `python app.py`.
4. Add environment variables such as `SECRET_KEY` and `YOUTUBE_API_KEY`.

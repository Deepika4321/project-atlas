import base64
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, urlencode

import cv2
import numpy as np
import requests
from dotenv import load_dotenv

load_dotenv()

PROMPT_TEMPLATE = """
You are a visual grounding assistant for an object tracking system.

Analyze the supplied image and the user's object description.

Identify the described object's dominant visible color and return HSV
thresholds that isolate that object from the background.

Return ONLY valid JSON in this exact structure:
{
  "color_name": "red",
  "hsv_lower": [0, 100, 80],
  "hsv_upper": [10, 255, 255],
  "confidence": 0.9
}

Rules:
- HSV values must be integers from 0 to 255.
- Lower values must not exceed upper values.
- Do not invent bounding boxes or image coordinates.
- Do not return Markdown or explanatory text.
- If the object cannot be identified, return low confidence.
"""


def offline_ground(prompt):
    text = prompt.lower()

    presets = {
        "red": ([0, 100, 80], [10, 255, 255]),
        "blue": ([90, 70, 50], [135, 255, 255]),
        "green": ([35, 60, 50], [85, 255, 255]),
        "yellow": ([18, 80, 80], [38, 255, 255]),
        "orange": ([8, 100, 80], [22, 255, 255]),
    }

    for color, bounds in presets.items():
        if color in text:
            return {
                "color_name": color,
                "hsv_lower": bounds[0],
                "hsv_upper": bounds[1],
                "confidence": 1.0,
                "source": "offline_mock",
            }

    raise ValueError(
        "Offline mode supports red, blue, green, yellow and orange."
    )


def validate_grounding(result):
    if not isinstance(result, dict):
        raise ValueError("Grounding response must be a JSON object.")

    lower = result.get("hsv_lower")
    upper = result.get("hsv_upper")
    color = result.get("color_name")
    confidence = result.get("confidence")

    if not isinstance(lower, list) or not isinstance(upper, list):
        raise ValueError("hsv_lower and hsv_upper must be arrays.")

    if len(lower) != 3 or len(upper) != 3:
        raise ValueError("HSV arrays must contain exactly 3 values.")

    for value in lower + upper:
        if type(value) is not int or not 0 <= value <= 255:
            raise ValueError("HSV values must be integers between 0 and 255.")

    if any(lower[i] > upper[i] for i in range(3)):
        raise ValueError("Invalid HSV range: lower value exceeds upper value.")

    if not isinstance(color, str) or not re.fullmatch(
        r"[a-zA-Z0-9 _-]{1,40}", color
    ):
        raise ValueError("Invalid color_name.")

    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not 0 <= confidence <= 1
    ):
        raise ValueError("confidence must be between 0 and 1.")

    return {
        "color_name": color,
        "hsv_lower": lower,
        "hsv_upper": upper,
        "confidence": float(confidence),
    }


def encode_frame(frame):
    if frame is None or not isinstance(frame, np.ndarray):
        raise ValueError("A valid image frame is required for live grounding.")

    ok, encoded = cv2.imencode(
        ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85]
    )

    if not ok:
        raise RuntimeError("Could not encode keyframe.")

    return base64.b64encode(encoded.tobytes()).decode("ascii")


class VisionGrounder:
    def __init__(self, mode="offline"):
        if mode not in ("offline", "live"):
            raise ValueError("Mode must be offline or live.")

        self.mode = mode
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.last_result = None
        self.last_sync_ms = None
        self.error = None

    def _api_settings(self):
        url = os.getenv("VISION_API_URL", "").strip()
        key = os.getenv("VISION_API_KEY", "").strip()
        model = os.getenv("VISION_MODEL", "").strip()
        provider = os.getenv("VISION_API_PROVIDER", "openai").strip().lower()

        if not url or not key or not model:
            raise RuntimeError(
                "Set VISION_API_URL, VISION_API_KEY and VISION_MODEL in .env"
            )

        if provider not in ("openai", "gemini"):
            raise ValueError("VISION_API_PROVIDER must be openai or gemini.")

        parsed = urlparse(url)

        if parsed.scheme != "https" and parsed.hostname not in (
            "localhost", "127.0.0.1"
        ):
            raise ValueError("Live API URL must use HTTPS.")

        return url, key, model, provider

    def _live_ground(self, prompt, frame):
        url, key, model, provider = self._api_settings()

        image_b64 = encode_frame(frame)

        if provider == "openai":
            return self._openai_request(
                url, key, model, prompt, image_b64
            )

        return self._gemini_request(
            url, key, model, prompt, image_b64
        )

    def _openai_request(self, url, key, model, prompt, image_b64):
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": PROMPT_TEMPLATE},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_b64}"
                            },
                        },
                    ],
                },
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }

        response = requests.post(
            url, headers=headers, json=payload, timeout=30
        )
        response.raise_for_status()

        data = response.json()
        content = data["choices"][0]["message"]["content"]

        if isinstance(content, list):
            content = "".join(
                item.get("text", "")
                for item in content
                if isinstance(item, dict)
            )

        result = validate_grounding(json.loads(content))
        result["source"] = "openai_compatible"
        return result

    def _gemini_request(self, url, key, model, prompt, image_b64):
        if "{model}" in url:
            endpoint = url.replace("{model}", model)
        else:
            endpoint = url.rstrip("/") + f"/{model}:generateContent"

        separator = "&" if "?" in endpoint else "?"
        endpoint += separator + urlencode({"key": key})

        payload = {
            "system_instruction": {
                "parts": [{"text": PROMPT_TEMPLATE}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": "image/jpeg",
                                "data": image_b64,
                            }
                        },
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
            },
        }

        response = requests.post(
            endpoint,
            json=payload,
            timeout=30
        )
        response.raise_for_status()

        data = response.json()
        content = data["candidates"][0]["content"]["parts"][0]["text"]

        result = validate_grounding(json.loads(content))
        result["source"] = "gemini"
        return result

    def _run(self, prompt, frame):
        started = time.perf_counter()

        if self.mode == "offline":
            result = offline_ground(prompt)
        else:
            result = self._live_ground(prompt, frame)

        result["_sync_completed_at"] = time.perf_counter()
        result["_sync_duration_ms"] = (
            result["_sync_completed_at"] - started
        ) * 1000

        return result

    def request(self, prompt, frame=None):
        if self.future is not None and not self.future.done():
            return self.future

        self.error = None
        self.future = self.executor.submit(self._run, prompt, frame)
        return self.future

    def poll(self):
        if self.future is not None and self.future.done():
            try:
                result = self.future.result()
                self.last_result = result
                self.last_sync_ms = result["_sync_completed_at"] * 1000
            except Exception as exc:
                self.error = str(exc)
            finally:
                self.future = None

        age = None

        if self.last_sync_ms is not None:
            age = max(
                0,
                (time.perf_counter() * 1000) - self.last_sync_ms
            )

        return self.last_result, age, self.error

    def close(self):
        self.executor.shutdown(wait=False, cancel_futures=True)

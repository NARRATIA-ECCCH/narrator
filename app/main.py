import io
import os

import torch
import yaml
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from PIL import Image
from transformers import AutoModelForImageTextToText, AutoProcessor

MODEL_ID = os.environ.get("MODEL_ID", "Qwen/Qwen3-VL-8B-Instruct")
DTYPE = os.environ.get("DTYPE", "bfloat16")
CONFIG_PATH = "config.yaml"

processor = AutoProcessor.from_pretrained(MODEL_ID)
model = AutoModelForImageTextToText.from_pretrained(MODEL_ID, dtype=getattr(torch, DTYPE), device_map="auto").eval()

app = FastAPI(title="Narratia Storytelling")


@app.post("/generate")
def generate(image: UploadFile | None = File(None), text: str | None = Form(None)):
    if image is None and text is None:
        raise HTTPException(status_code=400, detail="Empty request: provide at least one of image, text.")

    # The config is read at every request: edits to config.yaml apply without restarting the server.
    with open(CONFIG_PATH) as f:
        config = yaml.safe_load(f)

    if text is None:
        text = config["user_prompt"]

    content = [{"type": "text", "text": text}]
    if image is not None:
        # Large images are downscaled: the number of visual tokens grows with the resolution.
        pil_image = Image.open(io.BytesIO(image.file.read())).convert("RGB")
        pil_image.thumbnail((config["image_max_side"], config["image_max_side"]))
        content = [{"type": "image", "image": pil_image}, {"type": "text", "text": text}]

    messages = [
        {"role": "system", "content": [{"type": "text", "text": config["system_prompt"]}]},
        {"role": "user", "content": content},
    ]
    inputs = processor.apply_chat_template(
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
    ).to(model.device)

    with torch.inference_mode():
        output = model.generate(**inputs, **config["generation"])
    story = processor.decode(output[0, inputs["input_ids"].shape[-1]:], skip_special_tokens=True).strip()

    return {"story": story}

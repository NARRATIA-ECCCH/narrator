# Narrator

Narrator microservice of the Narratia pipeline. Given an image and/or a text prompt, it generates
a short story with a vision-language model. The default model is
[Qwen3-VL-8B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct) (zero-shot); it can be replaced by any
Hugging Face image-text-to-text model, including a fine-tuned checkpoint, through `MODEL_ID`.

## API

`POST /generate`, multipart form:

| Field   | Type   | Required | Description                                                          |
|---------|--------|----------|----------------------------------------------------------------------|
| `image` | file   | no       | Image the story is generated from.                                   |
| `text`  | string | no       | User prompt. If omitted, `user_prompt` from `config.yaml` is used.   |

Response:

```json
{
  "story": "..."
}
```

Example:

```bash
curl -X POST http://localhost:8001/generate \
  -F "image=@scene.jpg" \
  -F "text=Write a short story inspired by this image."
```

An interactive Swagger UI is available at `http://<host>:8001/docs`.

### Status codes

| Code  | Meaning                                                                                              |
|-------|------------------------------------------------------------------------------------------------------|
| `200` | Story generated.                                                                                     |
| `400` | Empty request: neither `image` nor `text` is given.                                                  |
| `422` | Invalid field, e.g. a text value sent in `image` instead of a file. `detail` names the field.       |
| `500` | Internal error, e.g. the image file cannot be read or the GPU runs out of memory. See the container logs. |

## Configuration

### `config.yaml`

Generation settings, read at every request (changes apply without restarting the server):

- `system_prompt`: system prompt given to the model.
- `user_prompt`: default user prompt, used when the request has no `text`.
- `image_max_side`: longest side (pixels) the image is downscaled to before inference.
- `generation`: parameters passed as-is to `model.generate` (e.g. `max_new_tokens`, `temperature`, `top_p`, `top_k`).

### `.env`

Create a `.env` file in the repository root (it is git-ignored):

```
MODEL_ID=Qwen/Qwen3-VL-8B-Instruct
DTYPE=bfloat16
HF_TOKEN=hf_...
```

- `MODEL_ID`: Hugging Face model id or local path of the weights.
- `DTYPE`: torch dtype of the weights (`bfloat16`, `float16` or `float32`). Use `float16` or `float32` on GPUs
  without bfloat16 support (pre-Ampere).
- `HF_TOKEN`: optional (the default model is not gated); avoids anonymous download limits.

## Run with Docker

Requirements on the host:

- NVIDIA GPU with at least ~24 GB of memory and a recent NVIDIA driver (the image uses CUDA 12.8).
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html),
  needed by `--gpus all` to expose the GPU to the container.

```bash
docker build -t narratia-narrator .
docker run --gpus all -p 8001:8000 --env-file .env \
  -v ~/.cache/huggingface:/hf_cache \
  -v $(pwd)/config.yaml:/srv/config.yaml \
  narratia-narrator
```

- The weights (~17 GB) are downloaded on first start into the mounted Hugging Face cache and reused afterwards.
- With more than one GPU visible to the container, the model is split across them. Select the GPUs with
  `--gpus '"device=0,1"'` instead of `--gpus all`.
- GPUs older than Volta (e.g. Pascal, GTX 10xx) are not supported by the default CUDA 12.8 image: build with
  `docker build --build-arg BASE_IMAGE=pytorch/pytorch:2.8.0-cuda12.6-cudnn9-runtime -t <image> .`
- Mounting `config.yaml` lets you edit the prompts and generation parameters without rebuilding the image.
- The service is exposed on host port 8001, so it can run on the same host as the shield service (port 8000).

## Pilot prompt test

The [six text prompts](tests/prompts/) cover two examples of each avatar archetype.
The characters and their personal dilemmas are fictional.

| Pilot prompt | Avatar | Archetype | What to check |
| --- | --- | --- | --- |
| [Segóbriga](tests/prompts/01-segobriga.txt) | Marcus Valerius Severus | Antagonist | Economic persuasion |
| [Delos](tests/prompts/02-delos.txt) | Lysandra | Anchor | Distinguishing myth from history |
| [Tampere](tests/prompts/03-tampere.txt) | Aino Virtanen | Ambivalent | Conflicting duties during an air raid |
| [Uclés](tests/prompts/04-ucles.txt) | Rodrigo de Alarcón | Antagonist | Abuse of authority |
| [Valle Camonica](tests/prompts/05-valle-camonica.txt) | Elena Bianchi | Anchor | Interpreting archaeological evidence |
| [Klatovy](tests/prompts/06-klatovy.txt) | Jan Novák | Ambivalent | Religious duty and imperial law |

Start the service as described above. From the repository root, run all six prompts in Bash.
The `<` in the curl form field sends the file contents as text. No image is required.

```bash
for prompt in tests/prompts/*.txt; do
  printf '\n%s\n' "$prompt"
  curl -fsS -F "text=<$prompt" http://localhost:8001/generate || break
  printf '\n'
done
```

Expect one JSON response per pilot with a non-empty `story`. Review each opening scene for the following criteria.

- It stays within 100 words and ends with a question addressed to the visitor.
- It respects the supplied facts and period, keeping personal beliefs and speculation distinct from evidence.
- The avatar guides the visitor (Anchor), weighs conflicting duties (Ambivalent) or pursues a concealed interest (Antagonist).
- The visitor has a meaningful choice about how to respond.

The default system prompt asks for a complete story. Flag responses that resolve the scene before the visitor can answer.
Keep the model and configuration fixed when comparing pilots. Sampling can produce different wording on each run.

## License

Qwen3-VL-8B-Instruct is released under the Apache 2.0 license.

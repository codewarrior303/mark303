from __future__ import annotations

import io
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

_MODEL_BASE_URL = "https://github.com/RapidAI/RapidLaTeXOCR/releases/download/v0.0.0"
_MODEL_FILES = ("image_resizer.onnx", "encoder.onnx", "decoder.onnx", "tokenizer.json")


def _ensure_latex_models() -> Path:
    cache_dir = Path.home() / ".cache" / "mark303" / "latex_ocr"
    cache_dir.mkdir(parents=True, exist_ok=True)
    for fname in _MODEL_FILES:
        target = cache_dir / fname
        if not target.exists() or target.stat().st_size == 0:
            tmp = cache_dir / f".{fname}.tmp"
            urllib.request.urlretrieve(f"{_MODEL_BASE_URL}/{fname}", tmp)
            tmp.replace(target)
    return cache_dir


class OnnxLaTeXOCR:
    """Lightweight NumPy-2-compatible ONNX LaTeX formula recognizer."""

    def __init__(self) -> None:
        from onnxruntime import GraphOptimizationLevel, InferenceSession, SessionOptions
        from tokenizers import Tokenizer

        model_dir = _ensure_latex_models()
        threads = min(4, max(1, (os.cpu_count() or 2) // 2))

        def make_session(path: Path) -> Any:
            opts = SessionOptions()
            opts.log_severity_level = 4
            opts.enable_cpu_mem_arena = False
            opts.intra_op_num_threads = threads
            opts.inter_op_num_threads = 1
            opts.graph_optimization_level = GraphOptimizationLevel.ORT_ENABLE_ALL
            return InferenceSession(
                str(path),
                sess_options=opts,
                providers=[("CPUExecutionProvider", {"arena_extend_strategy": "kSameAsRequested"})],
            )

        self.resizer = make_session(model_dir / "image_resizer.onnx")
        self.encoder = make_session(model_dir / "encoder.onnx")
        self.decoder = make_session(model_dir / "decoder.onnx")
        self.tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.max_dims = (672, 192)
        self.min_dims = (32, 32)
        self.bos_token = 1
        self.eos_token = 2
        self.max_seq_len = 256

    @staticmethod
    def _pad(img: Any, divable: int = 32) -> Any:
        import numpy as np
        from PIL import Image

        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        gray_pil = Image.alpha_composite(bg, rgba).convert("L")
        data = np.asarray(gray_pil, dtype=np.float32)
        d_min, d_max = float(data.min()), float(data.max())
        if d_max <= d_min:
            return Image.new("L", (32, 32), 255)
        data = (data - d_min) / (d_max - d_min) * 255.0
        if float(data.mean()) > 128.0:
            mask = data < 128.0
        else:
            mask = data > 128.0
            data = 255.0 - data
        ys, xs = np.nonzero(mask)
        if len(xs) == 0 or len(ys) == 0:
            return Image.new("L", (32, 32), 255)
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        crop = Image.fromarray(data[y0:y1, x0:x1].astype(np.uint8), mode="L")
        w, h = crop.size
        dims = []
        for val in (w, h):
            div, mod = divmod(val, divable)
            dims.append(divable * (div + (1 if mod > 0 else 0)))
        padded = Image.new("L", (dims[0], dims[1]), 255)
        padded.paste(crop, (0, 0))
        return padded

    def _minmax_size(self, img: Any) -> Any:
        import numpy as np
        from PIL import Image

        ratios = [a / b for a, b in zip(img.size, self.max_dims)]
        if any(r > 1 for r in ratios):
            scale = max(ratios)
            new_w = max(1, int(img.size[0] // scale))
            new_h = max(1, int(img.size[1] // scale))
            img = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        pw = max(img.size[0], self.min_dims[0])
        ph = max(img.size[1], self.min_dims[1])
        if (pw, ph) != img.size:
            padded = Image.new("L", (pw, ph), 255)
            padded.paste(img, (0, 0))
            img = padded
        return img

    def _preprocess(self, input_image: Any, r: float, w: int, h: int) -> tuple[Any, Any]:
        import numpy as np
        from PIL import Image

        resample = Image.Resampling.BILINEAR if r > 1 else Image.Resampling.LANCZOS
        resized = input_image.resize((max(1, w), max(1, h)), resample)
        pad_img = self._pad(self._minmax_size(resized))
        arr = np.asarray(pad_img.convert("L"), dtype=np.float32)
        norm = (arr - (0.7931 * 255.0)) / (0.1738 * 255.0)
        tensor = norm[None, None, :, :].astype(np.float32)
        return tensor, pad_img

    def __call__(self, image_bytes: bytes) -> str:
        import numpy as np
        from PIL import Image

        with Image.open(io.BytesIO(image_bytes)) as raw_img:
            pad_img = self._pad(raw_img)
        input_image = self._minmax_size(pad_img)
        r, w, h = 1.0, input_image.size[0], input_image.size[1]
        final_img = None
        resizer_in = self.resizer.get_inputs()[0].name
        for _ in range(10):
            h = max(1, int(h * r))
            final_img, pad_img = self._preprocess(input_image, r, w, h)
            res = self.resizer.run(None, {resizer_in: final_img})[0]
            argmax_idx = int(np.asarray(np.argmax(res, axis=-1)).reshape(-1)[0])
            w = (argmax_idx + 1) * 32
            if w == pad_img.size[0]:
                break
            r = w / float(pad_img.size[0])
        if final_img is None:
            return ""

        enc_in = self.encoder.get_inputs()[0].name
        context = self.encoder.run(None, {enc_in: final_img})[0]

        dec_inputs = [inp.name for inp in self.decoder.get_inputs()]
        out = np.array([[self.bos_token]], dtype=np.int64)
        mask = np.ones((1, 1), dtype=bool)
        for _ in range(self.max_seq_len):
            logits = self.decoder.run(
                None,
                {
                    dec_inputs[0]: out,
                    dec_inputs[1]: mask,
                    dec_inputs[2]: context,
                },
            )[0][:, -1, :]
            next_tok = int(np.asarray(np.argmax(logits, axis=-1)).reshape(-1)[0])
            out = np.concatenate([out, np.array([[next_tok]], dtype=np.int64)], axis=-1)
            if next_tok == self.eos_token:
                break
            mask = np.pad(mask, [(0, 0), (0, 1)], mode="constant", constant_values=True)

        tokens = out[0, 1:].tolist()
        if self.eos_token in tokens:
            tokens = tokens[: tokens.index(self.eos_token)]
        decoded = self.tokenizer.decode(tokens)
        cleaned = (
            "".join(decoded.split(" "))
            .replace("Ġ", " ")
            .replace("[EOS]", "")
            .replace("[BOS]", "")
            .replace("[PAD]", "")
            .strip()
        )
        return self._clean_latex(cleaned)

    @staticmethod
    def _clean_latex(s: str) -> str:
        text_reg = r"(\\(operatorname|mathrm|text|mathbf)\s?\*? {.*?})"
        letter = "[a-zA-Z]"
        noletter = r"[\W_^\d]"
        names = [x[0].replace(" ", "") for x in re.findall(text_reg, s)]
        s = re.sub(text_reg, lambda _: str(names.pop(0)), s)
        news = s
        while True:
            s = news
            news = re.sub(r"(?!\\ )(%s)\s+?(%s)" % (noletter, noletter), r"\1\2", s)
            news = re.sub(r"(?!\\ )(%s)\s+?(%s)" % (noletter, letter), r"\1\2", news)
            news = re.sub(r"(%s)\s+?(%s)" % (letter, noletter), r"\1\2", news)
            if news == s:
                break
        # Strip noisy multi-row array wrapper artifacts produced by tight box borders
        m = re.match(r"^\\begin\{array\}\{[a-z]+\}\{\{(.*?)\}\}\\\\.*\\end\{array\}$", s)
        if m:
            inner = m.group(1).strip()
            inner = re.sub(r"^\\left\[\s*(?:\\,)?", "", inner)
            inner = re.sub(r"(?:\\,)?\s*\\right\]$", "", inner)
            s = inner.strip()
        return s

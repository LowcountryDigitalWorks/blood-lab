"""Generate fake pattern matches at test time. No key or environment input."""
from pathlib import Path

label = "RSA PRIVATE KEY"
samples = {
    "short": "EXAMPLE" * 2 + "XX",
    "medium": "ExampleOnly" * 2,
    "long": "ExampleOnly" * 4,
    "pem": f"-----BEGIN {label}-----\nSYNTHETIC\n-----END {label}-----",
}
text = Path(__file__).with_name("receipt-synthetic.txt").read_text(encoding="utf-8")
for name, value in samples.items():
    text = text.replace("{{" + name + "}}", value)
if "{{" in text:
    raise ValueError("unknown sample field")
print(text, end="")

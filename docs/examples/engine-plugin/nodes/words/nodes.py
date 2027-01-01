"""A node pack, as in docs/PIPELINES.md: runs in a process of its own."""

import apollo


class Text(apollo.Node):
    INPUT_TYPES = {"required": {"text": ("STRING", {"default": "hello"})}}
    RETURN_TYPES = ("WORDS",)

    def run(self, text):
        return (text.split(),)


class Picture(apollo.Node):
    INPUT_TYPES = {"required": {"words": ("WORDS",)}}
    RETURN_TYPES = ("IMAGE",)

    def run(self, words):
        # One grey row, a pixel for each word.
        out = self.work_dir / "words.pgm"
        out.write_text(f"P2 {len(words) or 1} 1 255 " + " ".join(["128"] * (len(words) or 1)))
        return (out,)

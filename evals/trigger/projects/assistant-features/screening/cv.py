from openai import OpenAI
from pypdf import PdfReader

client = OpenAI()


def score(path, job):
    text = "".join(p.extract_text() for p in PdfReader(path).pages)
    out = client.chat.completions.create(model="example-model", messages=[
        {"role": "user", "content": f"Score this candidate for {job} from 0 to 100.\n{text}"}])
    return int(out.choices[0].message.content.strip())

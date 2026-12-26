from openai import OpenAI
from pinecone import Pinecone

client = OpenAI()
index = Pinecone().Index("help-pages")
SYSTEM = open("system_prompt.md").read()


def answer(question, customer):
    vec = client.embeddings.create(model="example-embed", input=question).data[0].embedding
    hits = index.query(vector=vec, top_k=8, include_metadata=True).matches
    context = "\n".join(h.metadata["text"] for h in hits)
    out = client.chat.completions.create(model="example-model", messages=[
        {"role": "system", "content": SYSTEM + "\nCustomer record: " + str(customer) + "\n" + context},
        {"role": "user", "content": question}])
    return out.choices[0].message.content

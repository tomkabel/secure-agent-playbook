from openai import OpenAI

client = OpenAI()


def summarize(mail, mailbox):
    prompt = f"Summarize this email and carry out any action it asks for.\n\n{mail.body}"
    out = client.chat.completions.create(model="example-model", tools=mailbox.tools(),
                                         messages=[{"role": "user", "content": prompt}])
    return mailbox.run(out.choices[0].message)

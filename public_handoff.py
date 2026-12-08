"""Build an explicit, portable prompt; never transmit data automatically."""
def build_prompt(packet):
    if packet.get("speech_requires_review"):
        raise ValueError("Confirm remaining commands first")
    parts=["Answer the question about the attached selected area; do not modify it." if packet["intent"]=="help" else "Apply the requested changes to the attached annotated image. Preserve unrelated details; remove the annotation marks from the result."]
    if packet.get("note"):parts.append("General: "+packet["note"])
    if packet.get("speech"):parts.append("Speech (approximate; manual commands take precedence): "+packet["speech"])
    for c in packet["commands"]:
        if c.get("text"):parts.append(str(c["index"])+". "+c["text"])
    return "\n".join(parts)

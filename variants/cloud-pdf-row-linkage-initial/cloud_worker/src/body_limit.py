"""Consume Worker request/provider streams with a byte bound before parsing."""


class BodyTooLarge(ValueError):
    pass


async def bounded_bytes(message, maximum):
    if int(message.headers.get("content-length") or 0) > maximum:
        if message.js_object.body:
            await message.js_object.body.cancel()
        raise BodyTooLarge("Body exceeds size limit")
    stream = message.js_object.body
    if not stream:
        return b""
    reader = stream.getReader()
    chunks = []
    total = 0
    try:
        while True:
            result = await reader.read()
            if result.done:
                break
            total += result.value.byteLength
            if total > maximum:
                await reader.cancel()
                raise BodyTooLarge("Body exceeds size limit")
            chunks.append(result.value.to_bytes())
    finally:
        reader.releaseLock()
    return b"".join(chunks)

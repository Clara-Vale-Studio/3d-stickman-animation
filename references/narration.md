# Bring your own voice track

Place the recording, including leading silence and pauses, in `voice/voice_raw.wav`. Use 48 kHz mono PCM. Pair it with `voice/words.json`. The following two-second example uses absolute seconds measured from the start of the file.

```json
{
  "total": 2.0,
  "segments": [
    {
      "id": "door",
      "text": "Doors open.",
      "t0": 0.3,
      "end": 1.4,
      "words": [
        {"w": "Doors", "s": 0.3, "e": 0.8},
        {"w": "open", "s": 0.9, "e": 1.4}
      ]
    }
  ]
}
```

Use matching IDs and text in script.json. Include every spoken word in order. Leave space at the end of the recording for the last caption. Each word needs a start and end within the total duration. For languages without spaces, use meaningful short caption groups. Use actual recorded timings and omit the draft flag. Skip the voice command, which would replace both files.

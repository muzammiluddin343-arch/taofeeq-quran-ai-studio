# TAOFEEQ QURAN AI Video Studio

An initial GitHub Actions pipeline that turns a Roman Urdu Islamic script into:
1. A scene-by-scene storyboard with emotions and camera directions.
2. Urdu narration audio.
3. Short animated 2D-style video clips.
4. A vertical 1080 x 1920, 30 FPS MP4 with captions and a TAOFEEQ QURAN text watermark.

This is an MVP. AI-generated Islamic content must be reviewed by a human before publication.

## Production flow

Roman Urdu script -> Gemini storyboard -> human review -> ElevenLabs Urdu narration -> Runway text-to-video clips -> FFmpeg assembly -> downloadable MP4 artifact.

## 1. Add API credentials safely

Create API keys directly with the providers:
- Gemini: https://aistudio.google.com/app/apikey
- ElevenLabs: https://elevenlabs.io/app/developers/api-keys
- Runway Dev: https://dev.runwayml.com/

In this GitHub repository, open **Settings -> Secrets and variables -> Actions -> New repository secret** and add:

| Secret name | Value |
|---|---|
| GEMINI_API_KEY | Google AI Studio API key |
| ELEVENLABS_API_KEY | ElevenLabs API key |
| ELEVENLABS_VOICE_ID | ID of your chosen Urdu-capable male voice |
| RUNWAYML_API_SECRET | Runway Dev API key |

Never paste API keys into source files, README, issues, or chat messages. Keep the repository private if your scripts or brand assets should not be public.

ElevenLabs v3 supports Urdu and expressive audio tags. Select a voice you have permission to use and test its pronunciation of Islamic names before full production. The workflow uses the v3 model so Urdu support and emotional direction are available.

## 2. Add your script

Replace the sample content in scripts/episode.txt with your complete Roman Urdu narration.

Include the source references beside claims, for example:
- Qur'an: Surah Al-Baqarah 2:153
- Hadith: collection name and hadith number, if applicable

The storyboard prompt tells Gemini not to invent references. Still, review output/review-notes.txt and output/storyboard.json against reliable Islamic sources before rendering or publishing.

## 3. Run a low-cost storyboard test

1. Open the repository's **Actions** tab.
2. Select **Generate TAOFEEQ QURAN Video**.
3. Click **Run workflow**.
4. Keep script_path as scripts/episode.txt.
5. Set max_scenes to 2.
6. Keep render_video set to false.
7. Run the workflow and download the artifact named taofeeq-quran-video-output.

This first stage uses Gemini 3.8 Flash to create the storyboard only; it does not call ElevenLabs or Runway. Gemini 3.8 Flash supports structured JSON outputs, which the pipeline uses for predictable scene planning.

## 4. Render a short video test

After checking the storyboard:
1. Run the workflow again.
2. Set max_scenes to 2.
3. Set render_video to true.
4. Download the artifact after the workflow completes.

This uses paid API credits for narration and video generation. Each scene currently generates one 5-second Runway clip; FFmpeg loops that clip underneath the scene's voice-over so the narration is not cut off. This is a prototype and can create repeated motion. For a polished longer episode, split narration into more short shots and use image references or rigged 2D characters.

To render every generated scene, set max_scenes to 0. This may use substantially more provider credits.

## 5. Output files

- output/storyboard.json - scenes, voice emotions, camera directions and visual prompts.
- output/review-notes.txt - references or claims requiring human review.
- output/captions.srt - generated Roman Urdu subtitle timings.
- output/references.srt - scene references shown near the end of each scene.
- output/taofeeq-quran.mp4 - final vertical video when render_video is true.

The workflow uploads output as a GitHub Actions artifact for 7 days.

## Islamic safety and editorial rules

- Never visually depict Allah, any Prophet, angels, or their body, face or silhouette.
- Use symbolic scenery and objects for prophetic stories.
- Never invent a Quranic verse, hadith quote, reference, or religious ruling.
- Check every quotation and reference before publication.
- Do not ask AI to render Arabic Quran text. Add Arabic from a verified mushaf during editing.
- Use only voice, footage, sound effects and music you have permission to publish.
- The generated visuals are not guaranteed to keep a character identical across different clips.

## Technical notes

- GitHub Actions runs the pipeline; it is not the video-generation model.
- Gemini 3.8 Flash creates a structured storyboard using the current Interactions API.
- ElevenLabs v3 provides Urdu speech generation with emotional audio tags.
- Runway Seedance 2.5 provides text-to-video generation.
- FFmpeg joins clips, matches narration, burns subtitles and exports MP4.
- The initial workflow is manual-dispatch only. It does not publish automatically to YouTube.

## Official API documentation

- Gemini API: https://ai.google.dev/gemini-api/docs
- ElevenLabs text-to-speech: https://elevenlabs.io/docs/api-reference/text-to-speech/convert
- Runway Dev API: https://docs.dev.runwayml.com/
- GitHub Actions: https://docs.github.com/actions

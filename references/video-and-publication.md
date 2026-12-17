# Video and Public Demonstration Publication

Use this reference when planning, editing, validating, publishing, or linking a project video. Publishing, uploading, replacing a public asset, or opening a PR requires task-specific user authorization. A local cut or completed upload task does not grant permanent upload permission.

## Decide whether a video helps

Inventory public repositories and existing public videos first. Choose projects with an observable workflow or result. Defer projects without runnable source or a meaningful demonstration, and record why. Do not produce one video per repository solely to meet a count.

Set a visitor outcome before scripting. Show the real task, evidence for the outcome, and one next step a new visitor can try. Label distinct datasets, examples, platforms, versions, and projects when switching between them.

Use synthetic or public demonstration data. Never expose private manuscript content, person-level survey data, credentials, local usernames, private paths, hostnames, internal IPs, session IDs, or private service names. Use a documented privacy review over the files that will be public. Manually inspect high-risk scenes that OCR may miss.

## A repeatable portfolio cut

Keep the project identity visible. Pick one problem and one result for the cover. Reuse typography, gutters, number styles, motion and the end card across projects. Give data analysis, writing and automation distinct accent colors. Keep actual interface colors intact. Start with a static hero and a link to the full demo. Compare a lightweight 8–15 second muted preview with the static cover inside the actual column. Supply a static fallback and an accessible text equivalent. Preserve the technical walkthrough.

For a 25–40 second introduction, show the task or a verified outcome by five seconds. Locate the real input, focus on the operation and highlight the result by thirty seconds. Finish with a copyable first action and expected result. Adapt timings to the evidence. When an on-screen result changes, synchronize both languages with the visible state. Keep captions clear of the result at desktop and narrow widths.

Keep the same label for the same object across cuts. Mark a different input, run or recorded version at the cut. Keep comparisons together or in a fixed position. Identify the field, group and step for each number. For a calculation, distinguish the number of inputs from the computed value and the process exit code.

Retain an asset index keyed by repository and revision with both original and candidate IDs, input hashes, exact crops, frame rate, edits, captions, output hashes and software versions. Compare stills and motion side by side. Ask an independent reviewer to identify the problem, result, caveat and first action without audio. Track disputed claims with a time or file and testable correction. Record any review still outstanding before proposing a rollout.

## Evidence and storyboard

For each scene record its time range, source recording or artifact, source hash, crop or window, claim, caption, and whether it is a real capture, rendered preview, illustration, synthetic example, or edit. Do not draw fake controls or fake terminal output into a real screenshot. Prefer placing callouts outside screenshot regions.

For edited recordings, keep source frame timestamps, operator log times and final cut positions separate. For variable frame rates, multiply each presentation timestamp by its time base. Select sequential image files by integer frame offset. Record the source mapping for retimed shots. Check both the chosen filenames and decoded pixels. A status indicator establishes what was visible at that moment. A confirmation log can follow the actual action.

Attribute actions accurately. A person, agent, script, application, mocked service, and synthetic fixture are not interchangeable operators. State failures, exit codes, retries, and recovery scope precisely. A passing test does not prove every configuration or platform.

Caption all narration and important audio. For bilingual publishing, prepare and validate each language track independently. Ensure muted viewing remains understandable using legible titles, callouts, and captions. Avoid sound or rapid transitions that obscure evidence.

## Production outputs

Agree on destination and format before rendering. Keep master, platform encodes, subtitle tracks, cover image, storyboard, source provenance, and validation receipt separate. Record SHA-256 for every final publication file. Keep a reproducible production script when it materially reduces future rework.

Short previews, full walkthroughs, animated README previews, and hero images serve different purposes. A preview demonstrates motion and a result in a few seconds. A walkthrough is paced for inspection and ends with a clear repository or installation action. Do not imply a short preview is a full tutorial.

## Local acceptance

Before upload, verify the exact final files.

- Confirm dimensions, frame rate, duration, codec, aspect ratio, and audio tracks for the destination.
- Full decode must succeed. Sample decoded frames at shot boundaries and representative points. Check for frozen or blank frames, clipping, unreadable text, unintended crops, and incorrect scene order.
- Step through the last frame of the old state and the first readable frame of the new one. Record the frame or presentation time and compare it with the first claim in the title, speech and each caption track. A question can lead the shot. Aim to introduce a result when the viewer can first read the evidence. If speech leads, consider moving the edit while keeping captions synchronized to speech.
- Parse each delivered SRT and VTT independently. Check language, timing, duration and readable line breaks. Match times and text across formats for the same edit and language. Compare operator, values, units and limits across translations, including burned-in text. Check speech and scene alignment in playback.
- Rank passages within each language by visible characters per second. For a repeated caption, count one reading interval only when identical cues touch. Replay the fastest passages at normal speed and mobile width before deciding what to shorten.
- Ensure the cover is legible at small sizes and identifies the project or result. Avoid misleading text, unrelated applications, and unsupported claims.
- Check each text face for missing glyphs, including mixed Chinese and English end cards. Test the detector with a known unsupported character. Compare exported frames with the source at both ends of a zoom. Keep enough real window context to identify the action and exclude unrelated panes.
- For interactive players, switch clips quickly, jump to a result and pause immediately. Scrub to the last frame and replay. Inspect paused screenshots at desktop and narrow widths for obscured evidence, stale captions and duplicate controls. Keep controls accessible. Move them or the captions outside the picture if necessary. Open a direct link to the example in a fresh tab and confirm the intended clip or trial step appears.
- For animated image previews, decode all frames and compare each frame duration against the intended rhythm. Check the duration distribution as well as total duration. Uneven frame durations can add up to the expected total.
- For paired playback, open the comparison link at narrow and desktop widths. Start at the beginning and at each marked comparison point. Before scrolling, check all four edges of both pictures and subtitles, then sample for clipping or overlap. Check each clock, active cue and video frame callbacks where supported. Record changes in total and dropped frame counts over the same interval. An offscreen video can advance without visible motion. Bring both players into view on launch and retest. Report browser samples separately from full playback and physical device testing.
- Exercise the actual subtitle controls while the video plays. Switch languages, turn subtitles off and restore them, and cross a cue boundary. Match the visible caption and language to the cue for the current playback position. If the page also uses native text tracks, check the active track and cue separately. For side-by-side playback, deliberately offset the two clocks so that the cues differ. Verify each side against its own time and subtitle source. Wait for the actual playback event and check that the controls settle within a recorded limit. Report test browsers and widths. If a guide refers to a corrected example, put a direct link to that exact copy beside the first action and label the older example separately. Download the file through the page and compare its digest with the tested copy. File-based SRT and VTT checks cover subtitle data.
- Scan public files and sampled frames for private information. State which files and frames were reviewed. Keep separate results for package integrity, source provenance, and privacy review with their respective inputs, coverage, and limitations.
- Map factual claims to sources. Generate SHA-256 values from the named files. Recompute each digest in review notes against its source as well as checking the package manifest. A valid package can contain a mistyped digest. Mark untested steps such as audio review or live playback as unverified.

### Reporting full playback

For each clip and caption language tested end to end, record the file digest, viewport, playback rate and elapsed time. Compare the actual clip, language and viewport combinations with the intended set before claiming full coverage. Include a start at zero, uninterrupted playback at normal speed, a natural end and a replay. In a comparison, verify that the longer clip keeps playing after the shorter one ends. Check frame callbacks throughout and compare the last presentation timestamp with the source. Report dropped frames as a change over the observed interval. Browser frame counters can include preload or replay.

Check each caption against its own clock and report which cues were observed. State the sampling interval and any time excluded around transitions. Inspect short or missed cues separately. Keep playback, precise transition timing, audible review and physical device testing separate. A successful run requires the expected cases and a clean overall result.

## Upload and readback

Check the live channel and publication ledger before uploading to prevent duplicates. Follow task-specific quotas, schedules, ownership and authorization. If upload intent is unclear, reconcile the remote video list and existing ledger before retrying.

For each upload, keep a ledger entry binding the exact uploaded file path and SHA-256 to the upload job or receipt and returned video ID. Record the independent readback time and checks. If the uploaded file identity or receipt-to-ID binding is missing, mark the local master-to-video-ID relationship UNVERIFIED. Do not infer it from title, duration, captions or thumbnail. If the platform does not expose a server-side file hash, state that byte identity at the platform could not be independently verified.

After upload, independently read back the video ID and verify visibility, processing state, title, description, thumbnail, captions, language settings, embeddability, and anonymous access as required. An upload response alone is not acceptance. Publish links only after the required checks pass.

## Links and maintenance

Use the confirmed video ID in the project README and profile. Verify that profile links, repository links, localized README links and thumbnails point to the same video. Exclude old versions, private cuts and superseded IDs. After a merge, read back the default branch and inspect the rendered public README.

Distinguish source, edit, encode, and upload revisions. Do not replace or delete an earlier public asset merely because a newer cut exists. Preserve publication identity and record an explicit successor relationship.

# Three figures with traceable evidence

## Figure 1 — work in progress and visible output

Capture the real target application with synthetic or approved public inputs. For a GUI, capture the active window at native resolution with its real controls and shadows. Include the relevant panels and only the auxiliary windows that explain a step. For a CLI, use original terminal frames with commands, output and the minimum context to identify them. Separate the full overview from the close-up of the result a visitor needs to read. Avoid piling up windows just to reach a count.

Record the repository and commit, software version, source basename and SHA-256, operator, recording time base, frame number and timestamp, crop as x/y/width/height in source pixels, scale, canvas location, and the claim each number supports. Store this map and raw inputs privately, for example in FIG-SOURCES.md. Re-extract samples and compare decoded crops pixel by pixel before composition. Check the top, bottom, underscores, minus signs, decimals and the ends of commands. Make copies for public use. Omit or re-record private material, including notifications and background tabs.

Use only authentic pixels for the screenshot. Put labels, numbers, line endpoints and underlines in the margin outside windows and shadow bounds. Never repaint a toolbar or retype output inside a captured panel. Label a typeset extract, diagram, cropped recording or rendered document accurately in the caption and NOTICE. A designed hero or video explainer can use separately identified overlays. Keep an annotated rendering distinct from the original capture.

For the included panorama template, use a white canvas at least 3352 px wide, normally 4400 px for a GUI. At 838 CSS px require labels of at least 14 px and bold numbers of at least 18 px. Compute effective size as source type size × displayed width / canvas width. On 4400 px, 75 and 96 px give 14.28 and 18.28 px. At a 324 px image width those become just 5.52 and 7.07 px. Supply a separate result crop, a readable adjacent sentence and a link to full resolution. Inspect in both light and dark themes. Do not label a simulated viewport a physical phone test.

At both desktop and narrow widths, ask a reader to find one result without zooming. For a calculation, ask which inputs produced the displayed result. Enlarge the crop if the evidence is too small. Hide the image and check that nearby selectable text still identifies the object, result and limitation.

The compositor should export the final raster hash and measured geometry. Each box uses left, top, right and bottom canvas coordinates. Windows and halos use identical keys. The halo encloses the actual shadow. Window stacks can overlap. The numbered labels and their text must clear each other and every halo. Export the actual collision list. Never set it to empty to hide a failure. For example, a minimal unshadowed terminal crop has this geometry.

    {"W":4400,"H":2450,"label_px":75,"num_px":96,
     "windows":{"terminal":[550,450,3900,2060]},
     "halos":{"terminal":[550,450,3900,2060]},
     "labels":[{"num":1,"text":"Mean score","box":[300,120,1030,260]}],
     "overlaps":[]}

Use `python3 -B scripts/audit_fig1_geometry.py features.png label-boxes.json` with Pillow. Add `--halos halos.json` only for older outputs with separately reconstructed bounds. The tool measures declared geometry and decodes the image. Inspect the actual composition, line paths, fonts, numbers, clipping and source correspondence as a separate check. Recheck the exported hash if any source changes.

## Figure 2 — architecture

Trace a single working example in the checked-out source. Label boxes with the real file, binary, endpoint or process and show input and output. Use solid arrows for requests, dashed arrows for results and a small text legend. Distinguish optional integrations, local storage and external systems. Do not draw a service where a function runs in process. Check every box against a source path and line or a direct runtime observation.

## Figure 3 — comparing methods or projects

For a [local comparison](project-readme-spec.md#comparing-two-local-methods), show how two source files handle the same input. Use each filename in the diagram and link both files in the accompanying text. Include the date you verified the results.

Prefer up to four key external projects in Figure 3 to keep the graphic readable. The accompanying table and prose can cover further relevant relationships. Distinguish code origins, required dependencies, design references and direct alternatives. For direct alternatives check for work in the past twelve months. Never hide a required legal credit or omit a material relationship to fit the diagram. Verify owner/repo, fork parent, stars, default branch commit date, SPDX identifier and the observation date. Use `gh api repos/OWNER/REPO` and query the default branch commit separately. A repository push date can reflect another branch. Check actual source, issues and PRs when drawing comparisons. A missing SPDX or NOASSERTION needs a license-file review. Give a specific similarity and difference in prose. Whether a project is a fork and whether code was reused require separate evidence.

## Export and read back

Keep the source. Prefer PNG or JPG for the README where allowed. For an SVG-only repository follow its existing checks, use generic font fallbacks, allow text margin and test embedded captures on GitHub. Supply localized alt text and an adjacent plain-text explanation. Avoid external SVG dependencies. Check the full-width image and the rendered column, the clickable target and the loaded image pixels.

For a zoomable figure, enter through the page a visitor will open. Compare the decoded full-size image with the intended source by digest and dimensions. At narrow and desktop widths, inspect the initial view before scrolling. Keep any version or scope note readable above the image and hide empty notes. Try the supported mouse, keyboard and touch controls. Reach a specific detail at the far edge, return to the overview, close it and check focus. Switch projects and check for a stale image, note or scroll position. A small scroll delta alone cannot establish reachability. Check the overall run for errors even if individual steps passed.

Use `python3 -B scripts/render_check.py OWNER/REPO --out review.json --shots shots` with Chrome and a fresh output location. For language variants supply the actual heading aliases and image selector from the page using `--help`. For a profile use its own headings and layout. Render only trusted local HTML. Check the returned URL, title, image decode, actual width and screenshot. A remote image HTTP response alone cannot show whether a browser displayed it.

# Social media graphics

Create once the slots used by the requested social graphic are approved.

## Required question

Require approved logo and palette for branded no-text graphics. Add approved typography only when readable text appears. Read those modules separately; never force typography for a no-text post.

Before generation, ask once for:

- Platform, aspect ratio, and number of outputs
- Exact text that must appear; “no text” is a valid answer
- Visual mode:
  - plain branded background/poster
  - mockup photography/application
- Any supplied photography or product assets

Preserve copy verbatim. Never invent sale language, CTA, claims, prices, contact details, or placeholder copy.

## Output contract

Social-media deliverables are flattened PNG/JPG graphics, not editable templates. Never promise or create PPTX, SVG, PSD, Figma, Canva, or layered files for this module.

Supported modules:

- square post
- 4:5 feed post
- 9:16 story
- carousel cover/body/CTA cards
- channel banner/cover

## Plain branded poster

Use `scripts/generate_image.py` (`POST /v1/images/edits` with `--reference`) for the finished graphic, or combine an AI background with deterministic ImageMagick/SVG typography overlay when strict letterform precision is required.

Pass references through repeated `--reference` flags (`Image0` is the first flag, `Image1` the second, and so on; use local PNG/JPG paths — never an `.svg` path):

- Exact approved logo PNG variant
- Approved typography specimen PNG (from `brandkit.py preview` screenshot)
- Any official product/photo reference

The prompt must state:

- Exact literal copy
- Display/body font family names and which text uses each
- Logo placement, scale, clear space, and color variant
- Text placement, hierarchy, alignment, line breaks, and contrast
- Exact palette roles
- Requested aspect ratio

Never install third-party Python imaging packages at runtime to fake a social graphic. Use `scripts/generate_image.py` (and ImageMagick/rsvg-convert if deterministic overlays or crops are required); use `posters-banners.md` when exact editable typography is requested.

```bash
python3 "$REPO_ROOT/scripts/generate_image.py" \
  --reference "$BRANDKIT_WORKDIR/logo/approved-logo-2048.png" \
  --reference "$BRANDKIT_WORKDIR/reviews/approved-typography.png" \
  --prompt-file "$BRANDKIT_WORKDIR/social-prompt.txt" \
  --size "1024x1536" \
  --output "$BRANDKIT_WORKDIR/social/post-draft.png"
```

Omit the typography reference for a no-text graphic and use only `--size` values supported by your configured `IMAGE_MODEL`. When your endpoint outputs `3:4` (e.g., `1024x1365` or `3:4`) instead of native `4:5`, compose with a centered 4:5 safe area and crop only the vertical excess with ImageMagick:

```bash
magick generated-3x4.png -gravity center -crop '100%x93.75%+0+0' +repage final-4x5.png
```

`convert` may replace `magick`. Verify the final pixel ratio exactly equals 4:5 and that no locked logo or copy crosses the crop boundary.

## Mockup photography/application

1. Create or use the mockup photograph first with its target surface blank. Follow `mockups.md` for the base scene.
2. Pass that exact mockup PNG path as the first `--reference` (`Image0`).
3. Pass the approved logo PNG as the second `--reference` (`Image1`).
4. Pass the approved typography specimen PNG as the third `--reference` (`Image2`).
5. Run `scripts/generate_image.py` (`POST /v1/images/edits`) to add the exact copy, logo, and approved typography to the blank surface.

Preserve `Image0`'s camera, crop, people, pose, lighting, materials, folds, shadows, perspective, environment, and background exactly. Change only the controlled social artwork/application.

## Typography fidelity

The approved typography specimen is mandatory whenever text appears. Name the exact display/body families in the prompt; never infer typography from the logo or palette.

After generation, check the output against the specimen. Retry once when the letterform character is visibly substituted. If the image model still cannot reproduce the approved typography, overlay the typography deterministically via SVG/`rsvg-convert` + ImageMagick or report the limitation instead of presenting the output as exact.

## Consistency and QA

- Exact copy and spelling
- Correct platform ratio
- Approved logo geometry and color variant
- Approved display/body typography character
- Readable hierarchy and text contrast
- Approved palette only
- No pseudo-text, extra logos, invented CTA, or unsupported claims
- All outputs in one set share the same Brand Lock

## Approval

Show all final graphics in chat and wait for ordinary feedback. Save the approved set through `approve_brandbook_element` with a stable key such as `social-media-graphics` and `required_slots: ["logo","palette"]`; add `"typography"` only for text-bearing graphics.

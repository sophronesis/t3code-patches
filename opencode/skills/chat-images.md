---
name: Chat Images
description: Show images, annotated frames, plots, or report visuals inline in the opencode desktop chat by uploading them to the persistent hplab image host (tailscale) and embedding markdown images. Use whenever the user asks to see, view, verify, or check images/charts/annotated frames in the conversation, whenever you have rendered annotated or processed images the user will want to inspect visually, or when asked to "show in chat" - any display of visual output in the chat timeline. Do NOT use for the opencode Review pane (browser.preview) unless chat display specifically fails.
---

Show images inline in the opencode desktop chat.

The desktop app renders markdown `![alt](url)` images inside assistant message text (even inside thinking blocks). The only reliable src scheme is plain http URLs; `file://`, bare paths, and `data:` URIs fail (broken icon or renderer stall - data: tested hanging at ~18 KB).

## Hosting: hplab image server (persistent, tailscale-only)

A systemd user service on hplab (`chat-images.service`, `Restart=on-failure`, linger enabled) runs a small upload+serve host:

- **bind:** hplab tailscale IP only, `http://<hplab-tailscale-ip>:8791` - reachable from fw16 and other tailnet devices, invisible outside the tailnet
- **root:** `~/data/chat_images` on hplab
- **GET** any file: open within the tailnet (no auth)
- **PUT/POST/DELETE**: require `Authorization: Bearer <token>`; the token lives on fw16 at `~/.config/chat-images/upload_token` (mirror: hplab `~/data/.chat_images_token`)
- survives reboots and ssh disconnects (systemd user unit + `loginctl enable-linger sph`)

## Procedure

1. Upload with a **unique dated filename** (uploads overwrite silently on name collision):
   ```bash
   TOKEN=$(cat ~/.config/chat-images/upload_token)
   NAME="$(date +%Y-%m-%d)_descriptive_name.jpg"
   curl -sS -X PUT -H "Authorization: Bearer $TOKEN" --data-binary @/path/to/image.jpg \
     "http://<hplab-tailscale-ip>:8791/$NAME"
   ```
   Success returns `stored <name> (<n> bytes)`. Batch several files in one loop.

2. Verify the public URL returns 200 before posting markdown:
   ```bash
   curl -s -o /dev/null -w "%{http_code}" "http://<hplab-tailscale-ip>:8791/$NAME"
   ```

3. Embed in your reply text:
   ```markdown
   ![alt text](http://<hplab-tailscale-ip>:8791/$NAME)
   ```
   Multiple images in one reply are fine (10+ verified). Resize images to ~700-1000 px wide before upload; big payloads waste the user's screen and bandwidth.

4. For grid/contact-sheet layouts, render tiles into one big image with cv2 first (annotate boxes, add filename captions), then upload the sheet.

## Failure modes (from real sessions)

- **Broken-image icon in chat**: server down or wrong path. Re-check with curl; restart the service if needed:
  ```bash
  ssh hplab 'systemctl --user is-active chat-images.service || systemctl --user restart chat-images.service'
  ```
- **429 / connection resets** when uploading many files in a loop: add `sleep 2` between sends and retry each failed send up to 3 times.
- **Renderer stall**: never embed `data:` URIs; never use `file://` or bare paths as src.
- **`read` on an image shows it to the agent only** - do not assume the user sees it in chat.

## Housekeeping

- Files persist on hplab disk (`~/data/chat_images`). Delete stale ones when a thread is done:
  ```bash
  TOKEN=$(cat ~/.config/chat-images/upload_token)
  curl -X DELETE -H "Authorization: Bearer $TOKEN" "http://<hplab-tailscale-ip>:8791/old_name.jpg"
  ```
- If hplab is unreachable entirely, fall back to the ephemeral localhost flow: `setsid nohup python3 -m http.server 8791 --bind 127.0.0.1 >/dev/null 2>&1 < /dev/null & disown` rooted at the images dir (plain `nohup ... &` dies with the tool shell - always setsid), and use `http://127.0.0.1:8791/...` URLs.

# Attribution

This repository is a modified derivative of:

- Upstream project: [bnvnvnv/code-assistant](https://github.com/bnvnvnv/code-assistant)
- Upstream license: MIT License
- Upstream copyright notice: preserved verbatim in [LICENSE](LICENSE)

The original source code remains attributable to its upstream authors and contributors. Publication of this clean derivative snapshot does not imply that the current maintainer authored the upstream work.

## Changes in This Edition

The derivative edition includes these material changes:

- remembers the selected prompt between runs;
- adds request timeouts for OpenAI-compatible APIs;
- improves screenshot and UI thread handling;
- adds an optional, token-protected local response preview that is disabled by default;
- avoids modifying the clipboard automatically;
- removes capture-exclusion and screen-recording-evasion behavior;
- removes hidden startup and proctoring-related positioning;
- updates documentation, defaults, and secret-handling guidance.

This repository is published with a new, clean Git history so local configuration secrets and unrelated upstream history metadata are not republished. The upstream repository link above is the canonical source reference.

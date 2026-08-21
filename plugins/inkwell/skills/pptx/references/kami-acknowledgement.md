# Kami Acknowledgement

The built-in `kami` style integrates selected assets and guidance from
[tw93/Kami](https://github.com/tw93/Kami). Special thanks to
[@tw93](https://github.com/tw93) for publishing Kami's restrained editorial
design system and slide-production guidance.

The imported source is pinned to commit
`8bf6f46f74b5b640fa5612736a5cd24c724b7eca`. Inkwell carries the Chinese
`slides-weasy.html` template as `assets/style/kami/templates/slide.html`, the
diagram templates, the Kami logo, the redistributable JetBrains Mono webfont,
and the general references used by slide authoring. It does not import resume
or other document templates, demos, showcase assets, renderer scripts, or
commercial CJK font binaries. TsangerJinKai remains a local/CDN fallback in the
upstream template rather than a redistributed file.

Inkwell applies these sources to its canonical HTML -> WeasyPrint PDF -> raster
PPTX workflow. Inkwell's flow-layout, evidence-slot, and full-size visual review
rules remain authoritative.

Kami is licensed under the MIT License:

```text
MIT License

Copyright (c) 2026 Tw93

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

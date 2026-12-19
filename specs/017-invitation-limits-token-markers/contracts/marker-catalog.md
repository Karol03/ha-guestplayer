# Visual Contract: Marker Catalog

The registry is local and shared by admin and player. `color_id` and `mark_id` are zero-based. Do not modify or reorder existing IDs. Select the path by `mark_id` and use the assigned palette color as `currentColor`.

| Color ID | Color |
|----------|-------|
| 0 | `#753D92` |
| 1 | `#442366` |
| 2 | `#9C2638` |
| 3 | `#A84B69` |
| 4 | `#B04B18` |
| 5 | `#87401A` |
| 6 | `#8A650A` |
| 7 | `#A08024` |
| 8 | `#31672F` |
| 9 | `#637D35` |
| 10 | `#006C70` |
| 11 | `#50877D` |
| 12 | `#2A4FA2` |
| 13 | `#23375C` |
| 14 | `#343034` |
| 15 | `#777068` |

| Mark ID | Sign | SVG path `d` |
|---------|------|--------------|
| 0 | Single stroke | `M8 26 L52 12` |
| 1 | Double stroke | `M8 16 L52 10 M12 29 L49 23` |
| 2 | Zigzag | `M5 30 L18 8 L32 29 L54 8` |
| 3 | Wave | `M5 24 Q16 2 28 22 T55 16` |
| 4 | Cross | `M14 5 L46 33 M43 4 L17 34` |
| 5 | Plus | `M30 4 L29 35 M10 20 L50 18` |
| 6 | Chevron | `M8 29 L30 7 L52 28` |
| 7 | Arrowhead | `M10 8 L50 19 L12 33` |
| 8 | Circle | `M48 18 C52 1 11 0 11 18 C5 40 56 39 48 18Z` |
| 9 | Spiral | `M49 10 C32 -9 3 6 8 25 C17 46 58 31 44 14 C33 1 16 16 29 24` |
| 10 | Loop | `M7 32 C51 2 4 -9 17 20 S55 42 53 8` |
| 11 | Crescent | `M40 4 C-3 5 -1 40 43 34` |
| 12 | Triangle | `M8 31 L29 5 L51 31 Z` |
| 13 | Diamond | `M29 3 L52 19 L31 36 L7 18 Z` |
| 14 | Square | `M10 6 L49 5 L48 33 L11 34 Z` |
| 15 | Bracket | `M46 4 Q3 2 9 23 Q13 36 45 34` |
| 16 | Single dot | `M30 20 L31 20` |
| 17 | Double dot | `M17 16 L18 16 M43 24 L44 24` |
| 18 | Triple dot | `M9 29 L10 29 M29 19 L30 19 M49 9 L50 9` |
| 19 | Exclamation mark | `M29 3 L30 24 M29 35 L30 35` |
| 20 | Check mark | `M8 21 L23 33 L52 5` |
| 21 | Anchor | `M30 5 L30 29 M8 18 Q30 43 52 18` |
| 22 | Fork | `M8 4 L29 23 L29 36 M51 3 L29 23` |
| 23 | Comb | `M7 8 L52 8 M13 9 L13 32 M29 9 L29 28 M46 9 L46 32` |
| 24 | Asterisk | `M30 3 L30 36 M7 11 L51 29 M7 29 L51 10` |
| 25 | Infinity | `M30 20 C3 -12 0 45 30 20 S57 -12 56 24 S39 28 30 20` |
| 26 | Crown | `M5 9 L16 29 L30 7 L44 29 L55 9` |
| 27 | Arrow | `M5 30 L51 7 M32 7 L51 7 L48 25` |
| 28 | Lightning bolt | `M37 3 L13 23 L32 20 L22 37` |
| 29 | Pyramid | `M11 28 L49 28 M20 17 L40 17 M27 6 L33 6` |
| 30 | Horseshoe | `M12 5 L12 20 Q12 38 30 35 Q49 35 49 18 L48 4` |
| 31 | Ladder | `M15 4 L15 35 M45 4 L45 35 M15 13 L45 13 M15 25 L45 25` |

- Each sign uses the exact registry path; marks should resemble simple handwritten ink strokes.
- SVG: `viewBox="-2 -2 64 44"`, `fill="none"`, `stroke="currentColor"`, `stroke-linecap="round"`, `stroke-linejoin="round"`. `stroke-width="4.5"` except IDs 16, 17 and 18, which use `8`.
- Display: `width: 32px`, `height: 24px`, `flex-shrink: 0`. All signs occupy the same space. Do not add a background, border, shadow or gradient or use emoji, external icon libraries or images.
- Queue title and artist typography are unchanged. Invalid IDs and unknown attribution render no sign.

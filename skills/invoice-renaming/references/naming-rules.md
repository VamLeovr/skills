# Naming Rules

## Target filenames

- `酒店-城市-mmdd.pdf`
- `酒店-专票-城市-mmdd.pdf`
- `水单-城市-mmdd.pdf`
- `滴滴-出发城市.pdf`
- `地铁-出发城市.pdf`
- `通行费-出发城市.pdf`
- `机票-出发城市-到达城市.pdf`
- `行程单-出发城市.pdf`
- `个人登机凭证-出发城市.pdf`
- `高铁-出发站-到达站-mmdd.pdf`

## Detection priorities

1. Existing filename hints
2. PDF text layer from `PDFKit`
3. OCR fallback from `Vision`
4. Type-specific text patterns
5. Place normalization rules

## Type mapping

- `滴滴出行-行程单` maps to `行程单`
- Railway electronic tickets map to `高铁`
- `酒店-专票` requires both a hotel signal and a special-invoice signal

## Place mapping

- Travel documents use the departure place, normalized to a usable city-level name when possible.
- Hotel and water-slip documents use the actual stay city and check-in date.
- Seller registration addresses are ignored for hotel-city extraction unless no stronger evidence exists.

## Collision handling

If the target name already exists, append `-2`, `-3`, etc.

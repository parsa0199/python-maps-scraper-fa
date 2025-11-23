# Google Maps Scraper

A Python script that scrapes business information from Google Maps using Playwright. Extracts place details, downloads images, and saves results to CSV.

## Features

- **Extracted Data:**
  - Business name, address, phone number, website
  - Review count and average rating
  - Place type, introduction, opening hours
  - Store services (shopping, pickup, delivery)
  - **Image downloads** (saved as place name)

- **Language Support:** Farsi/Persian (`fa`) by default
- **Unlimited Mode:** Scrape all available results with `-t 0`
- **Auto Organization:** Outputs saved to `media/outputs/`, images to `media/images/`

## Installation

```bash
pip install playwright pandas
playwright install chromium
```

## Usage

**Basic example:**
```bash
python main.py -s "car repair shops in tehran" -t 20
```

**Unlimited mode:**
```bash
python main.py -s "restaurants in tehran" -t 0
```

**Custom output:**
```bash
python main.py -s "hotels" -t 10 -o media/outputs/hotels.csv
```

### Arguments

- `-s, --search`: Search query (default: "car repair shops in tehran")
- `-t, --total`: Number of results. Use `0` for unlimited (default: 1)
- `-o, --output`: CSV file path (default: `media/outputs/result.csv`)
- `--append`: Append to existing file

## Output Structure

```
media/
  ├── images/      # Downloaded place images (named by place name)
  └── outputs/     # CSV files
```

**CSV columns:** `name`, `address`, `phone_number`, `website`, `reviews_count`, `reviews_average`, `place_type`, `introduction`, `opens_at`, `store_shopping`, `in_store_pickup`, `store_delivery`, `image_url`, `image_path`

## Configuration

Edit `Config.LANGUAGE` in `main.py` to change language (default: `"fa"` for Farsi).

## Notes

- Browser runs in visible mode (not headless)
- Press `Ctrl+C` to stop early
- Empty CSV columns are automatically removed
- Images are saved with sanitized place names (duplicates get numbered)
- The `media/` folder is gitignored

## License

MIT

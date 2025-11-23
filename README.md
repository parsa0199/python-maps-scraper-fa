# Google Maps Scraper

A Python script that scrapes business information from Google Maps using Playwright. Extracts place details including name, address, phone, website, reviews, hours, and more.

## Features

- **Extracted Data:**
  - Business name, address, phone number, website
  - Review count and average rating
  - Place type and introduction
  - Opening hours
  - Store services (shopping, pickup, delivery)

- **Language Support:** Configured for Farsi/Persian (`fa`) by default
- **Unlimited Mode:** Scrape all available results with `-t 0`
- **Flexible Output:** Custom CSV file paths and append mode

## Prerequisites

- Python 3.8+
- Playwright browser installed

## Installation

1. Install dependencies:
   ```bash
   pip install playwright pandas
   ```

2. Install Playwright browsers:
   ```bash
   playwright install chromium
   ```

## Usage

### Basic Usage

Get 20 results:
```bash
python main.py -s "car repair shops in tehran" -t 20
```

Scrape all available results (unlimited):
```bash
python main.py -s "restaurants in tehran" -t 0
```

### Command Line Arguments

- `-s, --search`: Search query for Google Maps (default: "car repair shops in tehran")
- `-t, --total`: Number of results to scrape. Use `0` for unlimited/all available results (default: 1)
- `-o, --output`: Output CSV file path (default: `result.csv`)
- `--append`: Append results to existing file instead of overwriting

### Examples

**Custom search with 20 results:**
```bash
python main.py -s "restaurants in tehran" -t 20
```

**Unlimited mode with custom output file:**
```bash
python main.py -s "hotels in tehran" -t 0 -o hotels.csv
```

**Append to existing file:**
```bash
python main.py -s "coffee shops" -t 10 -o results.csv --append
```

## Output

Results are saved to a CSV file with columns:
- `name`, `address`, `phone_number`, `website`
- `reviews_count`, `reviews_average`
- `place_type`, `introduction`
- `opens_at`
- `store_shopping`, `in_store_pickup`, `store_delivery`

Empty columns are automatically removed from the output.

## Configuration

The scraper is configured for Farsi language by default. To change the language, edit `Config.LANGUAGE` in `main.py`.

## Notes

- The browser window opens in visible mode (not headless)
- Press `Ctrl+C` to stop scraping early
- Progress is logged to the terminal
- Google Maps structure may change - XPath selectors may need updates

## License

MIT


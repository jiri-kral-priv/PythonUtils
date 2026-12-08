# PythonUtils

A small Python script that crawls a website and reports pages whose HTML source
contains a specified text.

## What it does

`hledani_odkazu.py` starts at a configured URL, follows links on the same host,
and searches each fetched HTML page for a case-insensitive match. It ignores
non-HTML responses and prints matching page URLs as it runs, followed by a
summary.

The crawl continues through all discovered same-host links; there is no page
limit or crawl delay. Use it only on websites you are authorized to crawl.

## Requirements

- Python 3
- `requests`
- `beautifulsoup4`

Install the dependencies:

```shell
python -m pip install requests beautifulsoup4
```

## Configure and run

Edit `START_URL` and `HLEDANY_TEXT` near the top of `hledani_odkazu.py`:

```python
START_URL = "https://example.com"
HLEDANY_TEXT = "text to find"
```

Then run:

```shell
python hledani_odkazu.py
```

The search is a literal substring search against the HTML source, including
text in attributes and scripts. It does not search rendered page content or
follow links to other hosts.

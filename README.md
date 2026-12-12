# PythonUtils

A small Python script that crawls a website and reports pages whose HTML source
contains a specified text.

## What it does

`hledani_odkazu.py` starts at a configured URL, follows links on the same host,
and searches each fetched HTML page for a case-insensitive match. It ignores
non-HTML responses, prints crawl progress and matching page URLs to the console,
and writes the results (starting with the URL and search text, followed by
findings and a list of tested pages with no match after `HOTOVO`) to a UTF-8
file named `nalezeno.txt`.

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

By default, occurrences of the search text inside multimedia file paths or names
(images, video, audio) are ignored, and each matching page prints snippets with
80 characters of context for the first 3 matches followed by the match count.
You can control both options via the CLI:

```shell
python hledani_odkazu.py --ignore-multimedia      # default: ignore multimedia paths/names
python hledani_odkazu.py --no-ignore-multimedia   # include multimedia paths/names
python hledani_odkazu.py --snippet                # default: print snippets and match count
python hledani_odkazu.py --no-snippet             # hide snippets
```

The search is a literal substring search against the HTML source, including
text in attributes and scripts. It does not search rendered page content or
follow links to other hosts.

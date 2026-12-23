# GeoVerio examples · 0.1.1

Two small web apps with one Python server. The default mode works offline using illustrative records. No account, dependency installation, external fonts or checkout payments are required.

## Try it locally

Run `python server.py` with Python 3.10 or later. Open **http://127.0.0.1:8376/** in a modern browser. Use `--port 8380` if another service is using the default port.

- **Checkout** — Enter `100 Main St` and select Chico. The sample $168 subtotal produces a $15.54 tax estimate and a $183.54 total. Choose **Review order** and edit the address to clear the previous estimate. No order or payment is sent.
- **Network** — Open **http://127.0.0.1:8376/network**. Inspect `8.8.8.8` and `1.1.1.1`. Missing city values appear as unavailable. The network does not establish a person’s location or identity.

## Opt in to live API calls

Obtain a [server key](https://www.geoverio.com/guides/projects-and-keys/) and set `GEOVERIO_API_KEY` in the server environment using your secret manager. Restart with `python server.py --live`. Check the live indicator before entering sample inputs. Each lookup, including debounced address searches, can consume quota. The selected address goes to the tax endpoint and submitted public IPs go to IP Lookup. Avoid sensitive inputs.

Stop with Ctrl+C. Restart without `--live` for sample data even if the variable remains set.

## How the examples work

| Local handler | GeoVerio endpoint in live mode |
| --- | --- |
| `/demo/address?q=...` | [Address Autocomplete](https://www.geoverio.com/docs/address-autocomplete) |
| `/demo/tax?address=...` | [Sales Tax Finder](https://www.geoverio.com/docs/sales-tax) |
| `/demo/network?ip=...` | [IP Lookup](https://www.geoverio.com/docs/ip-lookup) |

The checkout cancels outdated searches and only accepts resolved rates. It uses integer cents for the subtotal and rounds the estimated tax. Example amounts are illustrative. The backend only forwards selected fields to the browser. Inspect `lookup()` in `server.py` for the mappings.

This loopback-only server is for local learning. Do not expose it through a tunnel or public host. A deployed implementation needs authentication, abuse controls, quota enforcement, privacy review and a production HTTP server. Do not store the key in either HTML file.

## Tests

Run `python -B -m unittest -v`. The tests check offline fixtures, simulated live responses, missing rates, ZIP formatting and local request boundaries without sending traffic to GeoVerio.

## License

[MIT](LICENSE)

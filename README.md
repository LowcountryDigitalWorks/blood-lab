# blood-lab

Experimental [Blood](https://github.com/anomalyco/blood) v0.0.25 prototypes from Lowcountry Digital Works LLC.

**Non-production.** Blood is early pre-alpha. These packages are lab experiments only. They are not production services, and they are not a substitute for the Python, TypeScript, or Rust used for production work.

## Packages

### ledger-validator

Validates a JSON ledger document. The root may be an array of items, or an object with an `items` array.

Each item must have:

- `id`
- `name` or `title`
- `status`
- `url` or `bucket`

Duplicate ids, and duplicate urls/buckets (case-insensitive), are reported. Exit code `0` means valid, `1` means invalid, and `2` means the input could not be read or parsed.

Synthetic fixtures:

- `ledger-validator/fixtures/valid-ledger.json`
- `ledger-validator/fixtures/invalid-ledger.json`

### receipt-redactor

Scrubs common secret-shaped patterns from receipt text: bearer tokens, known token prefixes, long assignment values, and private, loopback, link-local, or CGNAT IPv4 addresses. Public addresses and ordinary text are left unchanged.

The fixture `receipt-redactor/fixtures/receipt-synthetic.txt` is synthetic. Every token-like value in it is fake.

### bloodpdf-demo

A small Node demo that renders `bloodpdf-demo/ldw-sample.html` to PDF with the `bloodpdf` WebAssembly package and bundled DejaVu Sans fonts. See `bloodpdf-demo/FONT-NOTICE.md`.

## Requirements

- Blood `0.0.25` for `ledger-validator` and `receipt-redactor`
- Node.js 20 or newer for `bloodpdf-demo`

## Build and test

From each Blood package directory:

```sh
cd ledger-validator
blood check
blood test
blood build
./ledger_validator fixtures/valid-ledger.json
./ledger_validator fixtures/invalid-ledger.json

cd ../receipt-redactor
blood check
blood test
blood build
./receipt_redactor fixtures/receipt-synthetic.txt
```

PDF demo:

```sh
cd bloodpdf-demo
npm ci
node render.mjs
```

`node render.mjs` writes `ldw-sample.pdf` and prints timing JSON.

## CI

`.github/workflows/ci.yml` installs Blood v0.0.25 on `ubuntu-latest`, verifies the release SHA-256, and runs `blood check` and `blood test` for `ledger-validator` and `receipt-redactor`.

## License

MIT. See [LICENSE](LICENSE). Bundled DejaVu fonts keep their own license, described in `bloodpdf-demo/FONT-NOTICE.md`.

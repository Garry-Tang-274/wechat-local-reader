# Upstream provenance

Source: [zhuobichen/weflow-cli](https://github.com/zhuobichen/weflow-cli), npm release [1.21.17](https://www.npmjs.com/package/weflow-cli/v/1.21.17). Its MIT notice is preserved in LICENSE.

* nt_common.py is the upstream shared NT schema, key derivation and decoding module.
* read_queries.py extracts the message/session SELECT and formatting functions from scripts/nt_decrypt.py. Local integration supplies already-authorized, read-only connections; upstream process scanning, bulk export, plaintext caching and send facilities are not included.

The JavaScript MCP SDK, Node.js, CPython, sqlcipher3-wheels and zstandard are distributed with their package licenses. Codex is obtained separately from OpenAI's official npm distribution when needed.


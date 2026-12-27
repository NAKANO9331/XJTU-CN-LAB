# XJTU-CN-LAB

Computer Network Experiments Repository
- Main Experiments: Spring 2025
- Supplementary In-Class Labs: 2 (Autumn 2024)

This repo includes the implementation of a WWW server; full usage instructions and operation commands are provided in the corresponding experiment report.

## Running the WWW server

The TLS key and certificate are not included. Generate a self-signed pair before starting the server:

```bash
cd LAB_8/wwwServer
openssl req -x509 -newkey rsa:2048 -nodes -keyout server.key -out server.crt -days 365 -subj "/CN=localhost"
python3 server.py
```

`server.py` uses the `cgi` module, so it needs Python 3.12 or earlier.

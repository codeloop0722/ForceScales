#!/bin/bash
cd "$(dirname "$0")"
python3 build/build_content.py || exit 1
python3 -m http.server 8080 --directory oss &
sleep 1
open http://localhost:8080 2>/dev/null || echo "打开 http://localhost:8080"
wait

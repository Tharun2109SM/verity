#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
rev=1110a243fdf4706b3f48f1d95db1a4f5529b4d41
mkdir -p data/model/1_Pooling
for name in config.json config_sentence_transformers.json modules.json 1_Pooling/config.json sentence_bert_config.json special_tokens_map.json tokenizer.json tokenizer_config.json vocab.txt onnx/model.onnx; do
 path="data/model/$name"; if [ "$name" = onnx/model.onnx ]; then path=data/model/model.onnx; fi
 if [ ! -s "$path" ]; then
   curl --fail --location --retry 4 --silent --show-error "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/$rev/$name" -o "$path.download"
   mv "$path.download" "$path"
 fi
done
if [ -f scripts/model.sha256 ]; then grep -v safetensors scripts/model.sha256 | shasum -a 256 -c -; fi

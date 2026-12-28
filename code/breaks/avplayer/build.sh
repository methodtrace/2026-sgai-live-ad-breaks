#!/bin/bash
# usage: build.sh <output binary>
cd "$(dirname "$0")" && nice -n 19 swiftc -swift-version 5 -O -suppress-warnings -o "$1" main.swift -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker Info.plist

# Ecosystem SBOM generators

Prefer tools already on PATH. Do not install generators into the target project unless the user asks. Fallbacks that need network installs are last resort.

## Multi-ecosystem (first choice for mixed repos)

```bash
# Anchore Syft — directory or image → SPDX or CycloneDX
syft dir:. -o cyclonedx-json=sbom.cdx.json
syft dir:. -o spdx-json=sbom.spdx.json
syft <image:tag> -o cyclonedx-json=sbom.cdx.json

# CycloneDX cdxgen — many language stacks + optional SPDX export
cdxgen -o sbom.cdx.json .
cdxgen --format spdx -o sbom.spdx.json .
```

## JavaScript / TypeScript

```bash
# Lockfile-aware (prefer)
cdxgen -t js -o sbom.cdx.json .
syft dir:. -o cyclonedx-json=sbom.cdx.json

# @cyclonedx/npm (when installed)
npx @cyclonedx/cyclonedx-npm --output-file sbom.cdx.json
```

## Python

```bash
cdxgen -t python -o sbom.cdx.json .
syft dir:. -o cyclonedx-json=sbom.cdx.json
# Poetry / pipenv / requirements: ensure the lockfile or pinned requirements used at build are present
```

## Rust

```bash
# Feature/target fidelity (invokes Cargo — avoid on untrusted trees)
cargo cyclonedx -f json --override-filename sbom
# or: cargo sbom --output-format cyclone_dx_json_1_6 > sbom.cdx.json

# Lockfile-oriented multi-tool
syft dir:. -o cyclonedx-json=sbom.cdx.json
```

## Go

```bash
cdxgen -t go -o sbom.cdx.json .
syft dir:. -o cyclonedx-json=sbom.cdx.json
# Ensure go.sum is present for reproducible transitive inventory
```

## Java / Maven / Gradle

```bash
cdxgen -t java -o sbom.cdx.json .
# Maven CycloneDX plugin when the project already wires it:
# mvn org.cyclonedx:cyclonedx-maven-plugin:makeAggregateBom
syft dir:. -o cyclonedx-json=sbom.cdx.json
```

## .NET

```bash
cdxgen -t dotnet -o sbom.cdx.json .
syft dir:. -o cyclonedx-json=sbom.cdx.json
```

## Ruby / PHP

```bash
cdxgen -t ruby -o sbom.cdx.json .   # Gemfile.lock
cdxgen -t php -o sbom.cdx.json .    # composer.lock
syft dir:. -o cyclonedx-json=sbom.cdx.json
```

## C / C++ and system libraries

No single lockfile. Inventory from:

1. Declared package deps (`vcpkg.json`, `conanfile`, `cpm`, WrapDB/`meson.build`, CMake `find_package` / `FetchContent`).
2. Linked shared libraries (`ldd` / `otool -L` on **built** artifacts the user authorized running).
3. Distro packages in container images via `syft <image>`.

Record name, version, and evidence path; use purl when a catalog identity exists (`pkg:generic/...` or distro purl). Mark unresolved native deps `[UNKNOWN]` in the human inventory.

## Containers and OS

```bash
syft <image:tag> -o cyclonedx-json=sbom-image.cdx.json
syft <image:tag> -o spdx-json=sbom-image.spdx.json
```

Include base-image components when the image is a deliverable.

## Minimal human inventory (spec mode)

When generators are unavailable or versions are not locked yet:

```markdown
## Software inventory (planned)
| Component | Ecosystem | Role | Version / constraint | Evidence |
|---|---|---|---|---|
| serde | rust/crates.io | serialize | `1` (workspace) | Cargo.toml |
| libssl | system/OpenSSL | TLS | [UNKNOWN] until link | planned |
```

## Validation (optional)

```bash
cyclonedx validate --input-file sbom.cdx.json 2>/dev/null || true
```

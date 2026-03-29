#!/usr/bin/env python
"""检查 colabdesign 依赖的安装情况"""
from importlib.metadata import version, PackageNotFoundError

# colabdesign 需要的依赖列表
required_packages = [
    'py3Dmol',
    'absl-py',
    'biopython',
    'chex',
    'dm-haiku',
    'dm-tree',
    'immutabledict',
    'jax',
    'jaxlib',
    'ml-collections',
    'numpy',
    'pandas',
    'scipy',
    'optax',
    'joblib',
    'matplotlib'
]

installed = []
missing = []

for package in required_packages:
    try:
        v = version(package)
        installed.append(f"{package}: {v}")
    except PackageNotFoundError:
        missing.append(package)

print("=" * 60)
print("ColabDesign 依赖检查结果")
print("=" * 60)
print(f"\n已安装 ({len(installed)}/{len(required_packages)}):")
for pkg in installed:
    print(f"  ✓ {pkg}")

print(f"\n缺失 ({len(missing)}/{len(required_packages)}):")
for pkg in missing:
    print(f"  ✗ {pkg}")

print("\n" + "=" * 60)
if missing:
    print("\n需要安装的包:")
    print(" ".join(missing))
else:
    print("\n所有依赖已安装！")

# RD 签名说明

本仓库所有 Android 包（`RD-<version>-<arch>-signed.apk`）都用同一把发布密钥签名，
证书自 2026-12-03 起固定不变。改证书会导致已安装的旧版本无法覆盖升级。

## 证书

| 字段 | 值 |
| --- | --- |
| Subject / Issuer | `CN=RD, OU=RD, O=RD, C=CN`（自签） |
| 密钥 | RSA 4096 |
| 序列号 | `0x11bd7d5bdf25812f` |
| 生效 | 2026-12-03 14:13:14 UTC |
| 到期 | 2054-04-20 14:13:14 UTC |
| SHA-256 指纹 | `84:92:4E:2E:C8:65:CE:FB:2C:A1:48:F2:FB:31:DE:1E:52:38:C3:72:F1:53:A5:66:38:F3:D8:7B:4A:10:71:3D` |

公钥证书：[`rd-release.crt`](rd-release.crt)（PEM）。

私钥不在本仓库内，以 GitHub Actions secret 的形式保存，见下节。

## CI 如何使用它

`.github/workflows/flutter-build.yml` 的 `Build rustdesk` 步骤先把
`signingConfigs.release` 改成 `signingConfigs.debug`，随后由
`r0adkll/sign-android-release` 用下面四个 secret 重新签名，签名方案为 v1 + v2 + v3：

| Secret | 内容 |
| --- | --- |
| `ANDROID_SIGNING_KEY` | 发布 keystore（PKCS#12）的 base64 |
| `ANDROID_ALIAS` | `rd` |
| `ANDROID_KEY_STORE_PASSWORD` | keystore 口令 |
| `ANDROID_KEY_PASSWORD` | 密钥口令 |

## 校验一个包

不需要 Android SDK：

```bash
python tools/verify_apk_signature.py RD-1.5.3-aarch64-signed.apk
```

输出里的 `cert_sha256` 应与上表指纹一致，`signatures` 应为 `VALID`，
`content_digest_matches` 应为 `True`。

也可以用 JDK 的 `jarsigner -verify` 看 v1 签名；它会对自签名证书报
"PKIX path building failed"，这是自签名证书无法上溯到根证书的正常现象，
不代表包未签名。

## 备份

keystore 与口令存放在仓库之外（`D:\BaiduSyncdisk\DSH\RustDesk-signing\`）。
该目录一旦丢失，就无法再发布可覆盖升级的新版本，请自行多重备份。

## 装哪个包

按手机的 CPU 架构选，选错会得到华为的 -103「该安装包未包含任何证书」——
那句提示具有误导性，实际是安装器在解析阶段就放弃了，不是文件真的没签名。

| 设备 | 选这个 |
| --- | --- |
| 近几年的真机（华为 Mate/Pura 系列、高通/麒麟 64 位机型） | `RD-<ver>-aarch64-signed.apk` |
| 很老的 32 位 ARM 设备、部分电视盒子 | `RD-<ver>-armv7-signed.apk` |
| 安卓模拟器、x86 平板 | `RD-<ver>-x86_64-signed.apk` |
| 不确定 | `RD-<ver>-universal-signed.apk`（三个 ABI 都含，约 79 MB） |

拿不准时先用 universal，能装上就说明包没问题，再按需换单个 ABI 的瘦包。

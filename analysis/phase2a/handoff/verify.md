## Kiểm tra sau giải nén

Mở PowerShell trong thư mục chứa SHA256SUMS.txt và chạy lệnh sau. Nếu có lỗi, dừng sử dụng và báo Kiên.

```powershell
Get-Content SHA256SUMS.txt | ForEach-Object {
    $expected, $file = $_ -split '  ', 2
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file -ErrorAction Stop).Hash -ne $expected) {
        throw "Sai checksum $file"
    }
}
```

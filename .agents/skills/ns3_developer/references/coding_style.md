# Quy chuẩn lập trình (Coding Style) ns-3

Khi viết code C++ trong ns-3, hãy tuân thủ các quy tắc sau:

## 1. Đặt tên
- **Tên lớp (Classes)**: Lạc đà viết hoa chữ cái đầu (CamelCase), ví dụ: `MyCustomHelper`.
- **Tên biến**: Chữ cái đầu viết thường, viết hoa các từ tiếp theo (camelCase), ví dụ: `packetSize`.
- **Hàm/Phương thức**: CamelCase, ví dụ: `DoSomething()`.
- **Biến thành viên (Member variables)**: Bắt đầu bằng tiền tố `m_`, ví dụ: `m_packetSize`.
- **Biến toàn cục (Global variables)**: Bắt đầu bằng tiền tố `g_`, ví dụ: `g_logLevel`.

## 2. Định dạng mã nguồn
- Thụt lề: Sử dụng 2 dấu cách (spaces), không dùng tab.
- Ngoặc nhọn: Đặt dấu ngoặc nhọn mở `{` trên một dòng mới.
  ```cpp
  if (condition)
    {
      // Thụt lề 2 dấu cách cho thân câu lệnh
      DoSomething ();
    }
  ```
- Khoảng trắng: Đặt một khoảng trắng trước dấu ngoặc đơn mở khi gọi hàm, ví dụ: `Simulator::Run ();` thay vì `Simulator::Run();`.

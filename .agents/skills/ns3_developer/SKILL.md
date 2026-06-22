---
name: ns3-developer
description: Hỗ trợ lập trình, biên dịch, chạy mô phỏng và phân tích kết quả trong ns-3.
---

# Hướng dẫn Phát triển ns-3

Kỹ năng này cung cấp các chỉ thị và thông tin tham khảo giúp bạn (Antigravity) hỗ trợ lập trình viên viết code C++, Python, chạy và gỡ lỗi mô phỏng trong ns-3 hiệu quả nhất.

## 1. Biên dịch và Chạy Mô phỏng
- Khi người dùng muốn chạy hoặc biên dịch, hãy định vị thư mục con chứa ns-3 (ở đây là `ns-3.41` trong `ns-allinone-3.41`).
- Cú pháp cấu hình: `./ns3 configure --enable-examples --enable-tests`
- Cú pháp biên dịch: `./ns3 build`
- Cú pháp chạy kịch bản (kịch bản nên nằm trong thư mục `scratch/`): `./ns3 run <tên_kịch_bản>` hoặc `./ns3 run "kịch_bản --tham-số=giá_trị"`

## 2. Quản lý Bộ nhớ và Đối tượng trong ns-3
- Sử dụng Smart Pointer `Ptr<T>` để tránh rò rỉ bộ nhớ cho mọi đối tượng kế thừa từ `ns3::Object` hoặc `ns3::SimpleRefCount`.
- Tạo đối tượng thông qua `CreateObject<T>()` (cho các lớp kế thừa từ `ns3::Object` và đã đăng ký TypeId) hoặc `Create<T>()` (cho các đối tượng đơn giản kế thừa từ `ns3::SimpleRefCount`).

## 3. Hệ thống Ghi log (Logging)
- Luôn định nghĩa component log ở đầu tệp nguồn C++:
  ```cpp
  NS_LOG_COMPONENT_DEFINE ("MySimulationScript");
  ```
- Sử dụng các macro ghi log thích hợp:
  - `NS_LOG_ERROR (...)`: Cho các lỗi nghiêm trọng.
  - `NS_LOG_WARN (...)`: Cảnh báo hành vi bất thường.
  - `NS_LOG_DEBUG (...)`: In thông tin gỡ lỗi chi tiết.
  - `NS_LOG_INFO (...)`: Các sự kiện tiến trình mô phỏng chính.

## 4. Hệ thống Sự kiện và Thời gian
- Lên lịch cho sự kiện bằng `Simulator::Schedule(Delay, &Hàm, tham_số...)`.
- Lấy thời gian hiện tại bằng `Simulator::Now()`.
- Chạy mô phỏng bằng `Simulator::Run()`, giải phóng tài nguyên bằng `Simulator::Destroy()`.

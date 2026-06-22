# Tối ưu hóa Năng lượng và Vùng phủ sóng trong NB-IoT bằng Học Tăng Cường (RL) và NS-3

Dự án này nghiên cứu và triển khai ứng dụng của Học Tăng Cường (Reinforcement Learning - RL) gồm các thuật toán DQN, PPO và SAC để tối ưu hóa thích ứng các tham số liên lạc ($T_{\text{inactivity}}$, $T_{\text{active}}$, $R_{\text{max}}$) trong mạng NB-IoT, giúp giảm thiểu tiêu thụ năng lượng và triệt tiêu lỗi truyền sóng (outage) so với giải thuật Heuristic chuyển mức tĩnh/động.

---

## 🛠️ Cấu trúc thư mục chính

- `env.py`: Định nghĩa môi trường Gym NB-IoT mô phỏng toán học (`NBiotEnergyEnv`).
- `train.py`: Tập lệnh huấn luyện thống nhất các kịch bản tĩnh, động, đa tác tử và mở rộng quy mô.
- `train_20ue_sac.py`: Tập lệnh phụ chạy huấn luyện nhanh SAC trên 20 UEs (30,000 steps).
- `run_cosimulation.py`: Chạy đồng mô phỏng, xuất lịch trình truyền tin cho NS-3 và tạo video trực quan hóa.
- `ns-allinone-3.41/ns-3.41/scratch/nbiot_stochastic.cc`: Script mô phỏng NS-3 đọc file lịch trình truyền dữ liệu từ Python.
- `ns-allinone-3.41/ns-3.41/scratch/nbiot_20ue_sac.cc`: Script mô phỏng NS-3 cơ bản cho 20 UEs.
- `baocao_btl.md`: Báo cáo chi tiết Bài tập lớn.

---

## 🚀 Hướng dẫn Sử dụng

### 1. Cài đặt môi trường và các thư viện cần thiết
Bạn có thể tự động cài đặt tất cả các thư viện Python (Stable-Baselines3, Gymnasium, PyTorch, Pillow, Numpy) và các công cụ biên dịch C++ cần thiết thông qua tập lệnh thiết lập tự động:
```bash
chmod +x setup_env.sh
./setup_env.sh
```

### 2. Huấn luyện các Agent RL

Tập lệnh [train.py](train.py) đã được tối ưu hóa hợp nhất làm tập lệnh huấn luyện chính duy nhất. Bạn có thể dễ dàng điều chỉnh số lượng thiết bị (UEs), thuật toán huấn luyện (SAC, DQN, PPO), số bước huấn luyện, và trạng thái môi trường (tĩnh hoặc động) qua các tham số dòng lệnh.

Các tham số chính:
* `-u`, `--ues`: Số lượng thiết bị UEs (Mặc định: `2`).
* `-m`, `--model`: Thuật toán sử dụng (`sac`, `dqn`, `ppo`) (Mặc định: `sac`).
* `-e`, `--env`: Kiểu môi trường (`static` hoặc `dynamic`) (Mặc định: `dynamic`).
* `-t`, `--timesteps`: Tổng số bước huấn luyện (Mặc định: `30000`).
* `--quick`: Chạy thử nghiệm nhanh (1000 bước huấn luyện).
* `--save`: Đường dẫn lưu tệp mô hình zip (Mặc định tự sinh: `<model>_<ues>ue_<env>`).
* `--eval-episodes`: Số episodes để đánh giá so sánh (Mặc định: `50`).

Cú pháp ví dụ:
```bash
# Huấn luyện mô hình SAC cho 20 UEs trong môi trường động 30,000 bước (để đồng mô phỏng):
python3 train.py --ues 20 --model sac --env dynamic --timesteps 30000 --save sac_20ue_30k

# Huấn luyện mô hình DQN cho 5 UEs trong môi trường tĩnh 50,000 bước:
python3 train.py -u 5 -m dqn -e static -t 50000

# Chạy kiểm tra nhanh (quick test) mô hình PPO cho 10 UEs:
python3 train.py -u 10 -m ppo --quick
```
Sau khi huấn luyện xong, mô hình tự động được đánh giá và so sánh trực tiếp với **Heuristic** và **5 cấu hình tĩnh (Static Baselines)**. Kết quả bảng so sánh được in ra màn hình và lưu lại vào tệp `comparison_<model>_<ues>ue_<env>.txt`.

---

### 3. Chạy Đồng Mô phỏng và Xuất Lịch trình (Co-Simulation)

Để so sánh trực quan hiệu năng giữa Heuristic (5-profile step chuẩn theo báo cáo) và SAC RL tối ưu trên kịch bản 20 UEs, chạy tập lệnh đồng mô phỏng:
```bash
python3 run_cosimulation.py
```
Tập lệnh sẽ thực hiện:
1. Tải mô hình đã huấn luyện từ `sac_20ue_30k.zip`.
2. Tạo lịch trình truyền tin cho Heuristic và SAC lần lượt tại:
   - `heuristic_schedule.txt`
   - `sac_schedule.txt`
3. Xuất ra tệp video trực quan hóa `sac_vs_heuristic_20ue.mp4` mô phỏng thời gian thực cùng biểu đồ so sánh năng lượng/trễ.

---

### 4. Chạy mô phỏng kiểm chứng trên NS-3

Các gói tin và sự kiện được lập lịch bởi Python có thể được đưa vào NS-3 để kiểm chứng hiệu năng truyền thông chính xác trên tầng mạng vật lý.

#### Bước A: Biên dịch NS-3
Di chuyển vào thư mục cài đặt NS-3 và tiến hành build:
```bash
cd ns-allinone-3.41/ns-3.41/

# Cấu hình nếu chạy lần đầu
./ns3 configure --enable-examples --enable-tests

# Biên dịch
./ns3 build
```

#### Bước B: Chạy kịch bản mô phỏng Stochastic
Sử dụng script `nbiot_stochastic` để đọc tệp lịch trình (`schedule.txt`) đã xuất từ bước Python và tạo dữ liệu mô phỏng NetAnim (`.xml`):

```bash
# Chạy kịch bản Heuristic
./ns3 run "nbiot_stochastic --schedule=../../heuristic_schedule.txt --xml=../../heuristic_trace.xml"

# Chạy kịch bản SAC RL tối ưu
./ns3 run "nbiot_stochastic --schedule=../../sac_schedule.txt --xml=../../sac_trace.xml"
```

Tệp trace sinh ra (`heuristic_trace.xml` và `sac_trace.xml`) có thể được mở bằng công cụ **NetAnim** của NS-3 để xem hoạt động truyền phát gói tin trực quan của 20 UEs xung quanh Trạm phát (Base Station/eNodeB).

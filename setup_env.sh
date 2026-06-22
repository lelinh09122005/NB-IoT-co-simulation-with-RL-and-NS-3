#!/bin/bash

# Dừng script nếu có lỗi xảy ra
set -e

echo "============================================================"
echo "  CÀI ĐẶT MÔI TRƯỜNG & THƯ VIỆN CHẠY NB-IOT RL & NS-3"
echo "============================================================"

# 1. Kiểm tra Python3
echo -e "\n[1/3] Kiểm tra Python3..."
if ! command -v python3 &> /dev/null; then
    echo "Lỗi: Python3 chưa được cài đặt trên hệ thống."
    exit 1
fi
echo "Đã tìm thấy: $(python3 --version)"

# 2. Cài đặt pip3 nếu chưa có
if ! command -v pip3 &> /dev/null; then
    echo "Không tìm thấy pip3. Đang cài đặt python3-pip..."
    sudo apt-get update
    sudo apt-get install -y python3-pip
else
    echo "Đã tìm thấy pip3."
fi

# 3. Cài đặt các thư viện Python cho Học tăng cường (RL) và Xử lý ảnh
echo -e "\n[2/3] Cài đặt các thư viện Python qua pip..."
pip3 install --upgrade pip
pip3 install stable-baselines3 gymnasium torch numpy pillow

# 4. Kiểm tra và cài đặt công cụ biên dịch cho NS-3 (nếu cần)
echo -e "\n[3/3] Kiểm tra bộ công cụ biên dịch C++ cho NS-3..."
if ! command -v g++ &> /dev/null || ! command -v cmake &> /dev/null; then
    echo "Thiếu g++ hoặc cmake. Đang tiến hành cài đặt bộ công cụ biên dịch..."
    sudo apt-get update
    sudo apt-get install -y build-essential cmake ninja-build python3-dev
else
    echo "Bộ công cụ biên dịch C++ (g++, cmake) đã sẵn sàng."
fi

echo "============================================================"
echo "  THIẾT LẬP HOÀN TẤT!"
echo "  Bây giờ bạn có thể sử dụng các lệnh sau:"
echo "  - Huấn luyện mô hình RL:  python3 train.py"
echo "  - Chạy đồng mô phỏng:     python3 run_cosimulation.py"
echo "============================================================"

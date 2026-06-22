# Tài liệu Tham khảo Nhanh API ns-3

## 1. Nodes và NetDevices
- **Node**: Đại diện cho một thiết bị phần cứng mạng (như máy tính, bộ định tuyến).
  ```cpp
  NodeContainer nodes;
  nodes.Create (2); // Tạo 2 node
  ```
- **NetDevice**: Card mạng kết nối Node với Kênh truyền (Channel).
  ```cpp
  PointToPointHelper pointToPoint;
  pointToPoint.SetDeviceAttribute ("DataRate", StringValue ("5Mbps"));
  pointToPoint.SetChannelAttribute ("Delay", StringValue ("2ms"));

  NetDeviceContainer devices;
  devices = pointToPoint.Install (nodes);
  ```

## 2. Giao thức và Địa chỉ IP
- **InternetStackHelper**: Cài đặt TCP/IP stack (IPv4, IPv6, UDP, TCP).
  ```cpp
  InternetStackHelper stack;
  stack.Install (nodes);
  ```
- **Ipv4AddressHelper**: Cấp phát địa chỉ IP cho thiết bị mạng.
  ```cpp
  Ipv4AddressHelper address;
  address.SetBase ("10.1.1.0", "255.255.255.0");
  Ipv4InterfaceContainer interfaces = address.Assign (devices);
  ```

## 3. Ứng dụng (Applications)
- Gửi dữ liệu qua mạng bằng UDP/TCP ứng dụng:
  ```cpp
  UdpEchoServerHelper echoServer (9); // Cổng 9
  ApplicationContainer serverApps = echoServer.Install (nodes.Get (1));
  serverApps.Start (Seconds (1.0));
  serverApps.Stop (Seconds (10.0));

  UdpEchoClientHelper echoClient (interfaces.GetAddress (1), 9);
  echoClient.SetAttribute ("MaxPackets", UintegerValue (1));
  echoClient.SetAttribute ("Interval", TimeValue (Seconds (1.0)));
  echoClient.SetAttribute ("PacketSize", UintegerValue (1024));

  ApplicationContainer clientApps = echoClient.Install (nodes.Get (0));
  clientApps.Start (Seconds (2.0));
  clientApps.Stop (Seconds (10.0));
  ```

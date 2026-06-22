#include "ns3/netanim-module.h"
#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <cmath>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE("NBiotStochasticSimulation");

// Function to send a UDP packet
void SendPacket(Ptr<Node> node, Ipv4Address destAddr, uint16_t port, uint32_t packetSize) {
    Ptr<Socket> socket = Socket::CreateSocket(node, UdpSocketFactory::GetTypeId());
    InetSocketAddress remote = InetSocketAddress(destAddr, port);
    socket->Connect(remote);
    Ptr<Packet> packet = Create<Packet>(packetSize);
    socket->Send(packet);
    NS_LOG_INFO("At " << Simulator::Now().GetSeconds() << "s, Node " << node->GetId() << " sent packet of size " << packetSize << " bytes.");
}

int main(int argc, char* argv[]) {
    std::string scheduleFile = "";
    std::string xmlFile = "nbiot_stochastic_trace.xml";
    uint32_t numUes = 20;

    CommandLine cmd(__FILE__);
    cmd.AddValue("schedule", "Path to the schedule file", scheduleFile);
    cmd.AddValue("xml", "Path to the output NetAnim XML file", xmlFile);
    cmd.Parse(argc, argv);

    if (scheduleFile.empty()) {
        std::cerr << "Error: --schedule parameter is required!" << std::endl;
        return 1;
    }

    Time::SetResolution(Time::NS);
    LogComponentEnable("NBiotStochasticSimulation", LOG_LEVEL_INFO);

    // Node 0 is BS, Nodes 1 to 20 are UEs
    NodeContainer bsNode;
    bsNode.Create(1);

    NodeContainer ueNodes;
    ueNodes.Create(numUes);

    InternetStackHelper stack;
    stack.Install(bsNode);
    stack.Install(ueNodes);

    PointToPointHelper pointToPoint;
    pointToPoint.SetDeviceAttribute("DataRate", StringValue("200Kbps"));
    pointToPoint.SetChannelAttribute("Delay", StringValue("10ms"));

    UdpEchoServerHelper echoServer(9);
    ApplicationContainer serverApps = echoServer.Install(bsNode.Get(0));
    serverApps.Start(Seconds(0.0));
    serverApps.Stop(Seconds(600.0));

    // Setup network interfaces and addresses
    std::vector<Ipv4Address> ueAddresses;
    for (uint32_t i = 0; i < numUes; ++i) {
        NodeContainer linkNodes;
        linkNodes.Add(bsNode.Get(0));
        linkNodes.Add(ueNodes.Get(i));

        NetDeviceContainer devices = pointToPoint.Install(linkNodes);

        Ipv4AddressHelper address;
        std::string subnet = "10.1." + std::to_string(i + 1) + ".0";
        address.SetBase(subnet.c_str(), "255.255.255.0");

        Ipv4InterfaceContainer interfaces = address.Assign(devices);
        ueAddresses.push_back(interfaces.GetAddress(0)); // eNodeB address on this interface is GetAddress(0)
    }

    // Get eNodeB IP (usually 10.1.x.1)
    Ipv4Address bsAddress = "10.1.1.1"; 

    // Create NetAnim trace file
    AnimationInterface anim(xmlFile);
    anim.SetConstantPosition(bsNode.Get(0), 50.0, 50.0);
    anim.UpdateNodeColor(bsNode.Get(0), 0, 0, 255);
    anim.UpdateNodeDescription(bsNode.Get(0), "eNodeB");

    double centerX = 50.0;
    double centerY = 50.0;
    double radius = 30.0;

    for (uint32_t i = 0; i < numUes; ++i) {
        double angle = i * 2 * M_PI / numUes;
        double x = centerX + radius * std::cos(angle);
        double y = centerY + radius * std::sin(angle);

        anim.SetConstantPosition(ueNodes.Get(i), x, y);
        anim.UpdateNodeColor(ueNodes.Get(i), 0, 255, 0);
        anim.UpdateNodeDescription(ueNodes.Get(i), "UE_" + std::to_string(i + 1));
    }

    // Read schedule file and schedule send events
    std::ifstream infile(scheduleFile);
    if (!infile.is_open()) {
        std::cerr << "Error: Could not open schedule file " << scheduleFile << std::endl;
        return 1;
    }

    uint32_t ueId;
    double sendTime;
    uint32_t packetSize;
    uint32_t scheduleCount = 0;

    // File format: ue_id  send_time  packet_size
    while (infile >> ueId >> sendTime >> packetSize) {
        if (ueId >= numUes) {
            std::cerr << "Warning: ueId " << ueId << " exceeds numUes " << numUes << ", skipping." << std::endl;
            continue;
        }
        // Schedule SendPacket at sendTime
        // Note: Node index for UEs is ueNodes.Get(ueId)
        // Destination address is eNodeB IP (which is the address on node 0 of the point-to-point link)
        // Since point-to-point links are individual, BS address for link i is 10.1.i+1.1
        std::string bsSubnetIp = "10.1." + std::to_string(ueId + 1) + ".1";
        Ipv4Address destAddress(bsSubnetIp.c_str());

        Simulator::Schedule(Seconds(sendTime), &SendPacket, ueNodes.Get(ueId), destAddress, 9, packetSize);
        scheduleCount++;
    }
    infile.close();

    std::cout << "Successfully read " << scheduleCount << " scheduled packet events from " << scheduleFile << std::endl;
    std::cout << "Running NS-3 Simulation with trace file: " << xmlFile << " ..." << std::endl;

    Simulator::Run();
    Simulator::Destroy();

    std::cout << "NS-3 Simulation completed successfully." << std::endl;
    return 0;
}

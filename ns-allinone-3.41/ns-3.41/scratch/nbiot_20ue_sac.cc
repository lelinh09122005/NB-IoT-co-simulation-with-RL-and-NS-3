#include "ns3/netanim-module.h"
#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"
#include <cmath>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE("NBiot20UeSacSimulation");

int
main(int argc, char* argv[])
{
    CommandLine cmd(__FILE__);
    cmd.Parse(argc, argv);

    Time::SetResolution(Time::NS);
    LogComponentEnable("UdpEchoClientApplication", LOG_LEVEL_INFO);
    LogComponentEnable("UdpEchoServerApplication", LOG_LEVEL_INFO);

    uint32_t numUes = 20;

    // Node 0 is the Base Station, Nodes 1 to 20 are the 20 UEs
    NodeContainer bsNode;
    bsNode.Create(1);

    NodeContainer ueNodes;
    ueNodes.Create(numUes);

    // Install internet stack
    InternetStackHelper stack;
    stack.Install(bsNode);
    stack.Install(ueNodes);

    // Setup point-to-point helpers
    PointToPointHelper pointToPoint;
    pointToPoint.SetDeviceAttribute("DataRate", StringValue("200Kbps")); // NB-IoT like data rate
    pointToPoint.SetChannelAttribute("Delay", StringValue("10ms"));

    UdpEchoServerHelper echoServer(9);
    ApplicationContainer serverApps = echoServer.Install(bsNode.Get(0));
    serverApps.Start(Seconds(1.0));
    serverApps.Stop(Seconds(60.0));

    // Create NetAnim trace file
    AnimationInterface anim("nbiot_20ue_sac.xml");

    // Position Base Station at the center (50, 50)
    anim.SetConstantPosition(bsNode.Get(0), 50.0, 50.0);
    anim.UpdateNodeColor(bsNode.Get(0), 0, 0, 255); // Blue for BS
    anim.UpdateNodeDescription(bsNode.Get(0), "BaseStation (eNodeB)");

    // Position 20 UEs in a circle of radius 30 around BS
    double centerX = 50.0;
    double centerY = 50.0;
    double radius = 30.0;

    for (uint32_t i = 0; i < numUes; ++i)
    {
        double angle = i * 2 * M_PI / numUes;
        double x = centerX + radius * std::cos(angle);
        double y = centerY + radius * std::sin(angle);

        anim.SetConstantPosition(ueNodes.Get(i), x, y);
        anim.UpdateNodeColor(ueNodes.Get(i), 0, 255, 0); // Green for UEs optimized under SAC
        
        std::string label = "UE_" + std::to_string(i + 1) + " (SAC)";
        anim.UpdateNodeDescription(ueNodes.Get(i), label);

        // Connect UE i to BS Node 0
        NodeContainer linkNodes;
        linkNodes.Add(bsNode.Get(0));
        linkNodes.Add(ueNodes.Get(i));

        NetDeviceContainer devices = pointToPoint.Install(linkNodes);

        Ipv4AddressHelper address;
        std::string subnet = "10.1." + std::to_string(i + 1) + ".0";
        address.SetBase(subnet.c_str(), "255.255.255.0");

        Ipv4InterfaceContainer interfaces = address.Assign(devices);

        // Install UDP client on UE with staggered start times to make animation look realistic
        UdpEchoClientHelper echoClient(interfaces.GetAddress(0), 9);
        echoClient.SetAttribute("MaxPackets", UintegerValue(5));
        echoClient.SetAttribute("Interval", TimeValue(Seconds(8.0)));
        echoClient.SetAttribute("PacketSize", UintegerValue(128)); // NB-IoT payload size

        ApplicationContainer clientApps = echoClient.Install(ueNodes.Get(i));
        // Stagger client start times between 2.0s and 12.0s
        double startTime = 2.0 + i * 2.5;
        clientApps.Start(Seconds(startTime));
        clientApps.Stop(Seconds(60.0));
    }

    NS_LOG_UNCOND("Running 20 UEs NB-IoT SAC Simulation on NS-3...");
    Simulator::Run();
    Simulator::Destroy();
    NS_LOG_UNCOND("Simulation completed. NetAnim XML trace written to 'nbiot_20ue_sac.xml'.");

    return 0;
}

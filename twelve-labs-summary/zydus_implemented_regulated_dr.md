# How ZyDus implemented regulated DR on AWS
## Introduction
Disaster recovery (DR) strategies implemented by ZyDus Life Sciences, a global pharmaceutical company, using Amazon Web Services (AWS) Elastic Disaster Recovery. The presentation covers the challenges faced by ZyDus, the scope of the DR project, the technical architecture, and the benefits of the implemented solution.
## DR Strategies Identified
1. **AWS Elastic Disaster Recovery (DRS)**
2. **Active-Active Setup**
3. **Multi-Region Deployments**
4. **Tape Backup**
5. **DR Playbooks and Testing**
## Detailed Analysis
### AWS Elastic Disaster Recovery (DRS)
- **Explanation**: AWS DRS is a purpose-built service for disaster recovery that supports a wide range of operating systems and technology stacks. It provides minimal RPO (Recovery Point Objective) and RTO (Recovery Time Objective) without the extensive cost of running duplicate servers.
- **Merits/Benefits**:
  - **Minimal RPO and RTO**: Achieves RPO in few seconds and RTO in few minutes.
  - **Cost Efficiency**: Reduces the total cost of ownership (TCO) compared to active-active setups.
  - **Flexibility**: Supports on-premises, cloud, and hybrid environments.
  - **Security and Compliance**: Ensures data integrity and compliance with regulatory requirements.
- **Limitations/Challenges**:
  - **Initial Setup Complexity**: Requires setting up replication agents and defining launch templates.
  - **Network Dependency**: Relies on a resilient network architecture to ensure minimal RPO.
- **Use Cases/Scenarios**: Ideal for large-scale, complex IT infrastructures with stringent regulatory compliance requirements.
- **Cost Considerations**: Lower cost compared to active-active setups, but requires investment in network infrastructure and initial setup.
### Active-Active Setup
- **Explanation**: An active-active setup involves running duplicate servers in different locations to ensure near-real-time data replication and failover.
- **Merits/Benefits**:
  - **Near-Real-Time Replication**: Ensures minimal data loss and downtime.
  - **High Availability**: Provides continuous operation without a single point of failure.
- **Limitations/Challenges**:
  - **High Cost**: Requires significant investment in hardware and operational costs.
  - **Complexity**: Difficult to manage and maintain multiple active environments.
- **Use Cases/Scenarios**: Suitable for mission-critical applications with zero tolerance for downtime.
- **Cost Considerations**: High operational and capital costs.
### Multi-Region Deployments
- **Explanation**: Deploying applications across multiple AWS regions to ensure redundancy and failover capabilities.
- **Merits/Benefits**:
  - **Geographic Redundancy**: Provides protection against regional disasters.
  - **Latency Reduction**: Improves performance by serving users from the nearest region.
- **Limitations/Challenges**:
  - **Network Complexity**: Requires a resilient network architecture to ensure low latency.
  - **Cost**: Higher costs due to multiple region deployments and network infrastructure.
- **Use Cases/Scenarios**: Ideal for global organizations with a need for high availability and low latency.
- **Cost Considerations**: Higher costs compared to single-region deployments.
### Tape Backup
- **Explanation**: Traditional method of backing up data to tapes and storing them at a secure location.
- **Merits/Benefits**:
  - **Cost-Effective**: Lower initial investment compared to cloud-based solutions.
  - **Simplicity**: Easy to implement and manage.
- **Limitations/Challenges**:
  - **High RPO and RTO**: Long recovery times and potential data loss.
  - **Manual Processes**: Requires manual intervention for backup and recovery.
- **Use Cases/Scenarios**: Suitable for small-scale operations with limited budget.
- **Cost Considerations**: Lower initial costs but higher operational costs due to manual processes.
### DR Playbooks and Testing
- **Explanation**: Regularly testing and validating the DR solution through drills and simulations.
- **Merits/Benefits**:
  - **Data Integrity**: Ensures that data remains intact and available during a disaster.
  - **Compliance**: Meets regulatory requirements for periodic testing and validation.
- **Limitations/Challenges**:
  - **Resource Intensive**: Requires significant resources for regular testing.
  - **Alert Fatigue**: Can lead to alert fatigue if not managed properly.
- **Use Cases/Scenarios**: Essential for all DR solutions to ensure readiness and compliance.
- **Cost Considerations**: Lower costs compared to the risks of non-compliance and data loss.
## Comparative Summary
| Strategy                  | RPO (Recovery Point Objective) | RTO (Recovery Time Objective) | Cost Efficiency | Flexibility | Security & Compliance |
|---------------------------|--------------------------------|--------------------------------|-----------------|-------------|-----------------------|
| AWS Elastic Disaster Recovery (DRS) | Few seconds                  | Few minutes                    | High            | High        | High                  |
| Active-Active Setup       | Near real-time                 | Near real-time                 | Low             | Low         | High                  |
| Multi-Region Deployments  | Few seconds                    | Few minutes                    | Medium          | High        | High                  |
| Tape Backup               | 24+ hours                      | 24+ hours                      | High            | Low         | Low                   |
| DR Playbooks and Testing  | N/A                            | N/A                            | Medium          | High        | High                  |
## Key Takeaways
- **Minimal RPO and RTO**: Achieving RPO in few seconds and RTO in few minutes is crucial for pharmaceutical companies.
- **Cost Efficiency**: AWS DRS provides a cost-effective solution compared to traditional methods.
- **Network Resilience**: A resilient network architecture is essential for ensuring minimal RPO.
- **Compliance**: Regular testing and validation are necessary to meet regulatory requirements.
- **Flexibility**: Supporting diverse environments and technology stacks is important for large-scale DR solutions.
## Recommendations
- **Implement AWS DRS**: For large-scale, complex IT infrastructures with stringent regulatory compliance requirements.
- **Regular Testing**: Conduct regular DR drills and simulations to ensure data integrity and compliance.
- **Invest in Network Infrastructure**: Ensure a resilient network architecture to support minimal RPO.
- **Evaluate Multi-Region Deployments**: For global organizations with a need for high availability and low latency.
- **Consider Active-Active Setup**: For mission-critical applications with zero tolerance for downtime, despite the higher costs.

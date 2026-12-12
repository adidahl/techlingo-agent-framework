# Module assessment

You learned how Contoso Manufacturing can remove broad direct management access, preserve its approved Bastion path, and use just-in-time access for direct maintenance exceptions. Test your understanding of JIT configuration, access requests, and adoption workflows with the following questions.

### 1. A VM has JIT configured for RDP port 3389, there's no active access grant, and no existing rule overrides the JIT restriction. How is a new inbound RDP connection handled?

- The connection is allowed because JIT restrictions take effect only after the first request
- It's blocked until an authorized request opens the required path
- The port opens for the requesting user's source IP address for a default period of 3 hours

### 2. A user submits a JIT access request from Defender for Cloud for a JIT-enabled VM. Which parameters should the user review and set?

- The ports to open, the source IP range, and the duration of access
- Only the port number, because the detected source IP and default duration never need review
- The port to open, the duration, and a PIM activation code for the Security Admin role

### 3. An organization wants its approved provisioning workflow to configure JIT for eligible new VMs and monitor applicable Defender for Cloud assessments. Which approach meets both requirements?

- Assign only the JIT audit built-in
- Configure JIT through the provisioning workflow using supported JIT deployment resources or PowerShell, and assign the audit built-in for monitoring
- Enable Defender for Servers Plan 2 and take no further action

# Tactet Software License Agreement

Version 1.0 — Effective November 22, 2026

Copyright (c) 2025–2026 Tactet, Inc. All rights reserved.

The Tactet Agent Server is proprietary software owned by Tactet, Inc. ("Tactet") and is licensed, not sold. Availability of its source code, including through a public source repository or package index, does not make the Software open-source software and does not grant any rights except those expressly provided by this Agreement, independently granted under the GitHub Terms where applicable, or provided by applicable law.

IMPORTANT — READ CAREFULLY. This is a legal agreement between you and Tactet. This Agreement is presented for your acceptance when you request or are issued a License Key. By clicking to accept this Agreement, by obtaining or using a License Key, by installing, activating, running, or otherwise using the Software, or by exercising any right granted under this Agreement after having had an opportunity to review it, you agree to be bound by this Agreement. If you do not agree to this Agreement, do not accept it, do not obtain a License Key, and do not install, run, or otherwise use the Software.

If you accept this Agreement on behalf of a company or other entity, you represent that you have authority to bind that entity, and "you" means that entity.

The Software is licensed for business, professional, and evaluation use by organizations and by individuals acting in a business or professional capacity. Section 17 applies if you are nonetheless a consumer under applicable law.

## 1. Definitions

"Affiliate" means an entity that controls, is controlled by, or is under common control with you.

"Agent" means a software agent, assistant, workflow, tool, or other automation that is created, registered, described, managed, searched, selected, executed, or operated using the Software.

"Agent Description" means the name, description, metadata, prompts, schemas, capabilities, configuration, and other information that describes an Agent for purposes of discovery, search, selection, execution, or use.

"Authorization" means valid, current authorization to run the Software that is issued, verified, renewed, or revoked by Tactet-Controlled Systems by means of a License Key or otherwise.

"Authorized Users" means you, your employees, employees of your Affiliates acting on your behalf, and contractors engaged by you to create Agents specifically for your own business purposes.

"Documentation" means the documentation for the Software and the Tactet Services that Tactet makes available from time to time.

"GitHub Terms" means the GitHub Terms of Service governing public repositories, solely to the extent they grant rights to third parties as a result of Tactet making a repository public.

"Intended Use" means using the Software in connection with your authorized use of the Tactet Services under the Service Agreement to create, manage, search, select, execute, and operate Agents and Agent Descriptions created by Authorized Users for your own business purposes.

"License Key" means any key, token, credential, or other identifier issued by Tactet that is used to obtain or maintain Authorization.

"Tactet Cloud Service" means the hosted services, platforms, and application programming interfaces operated by or for Tactet and made available at tactet.com, its subdomains, or any other domain that Tactet designates in the Documentation or in writing, including the Tactet Cloud Service APIs.

"Tactet Cloud Service APIs" means the programmatic interfaces of Tactet Cloud Service.

"Tactet-Controlled Systems" means Tactet Cloud Service and any other systems operated by or for Tactet that issue, verify, renew, or revoke Authorization.

"Tactet Services" means Tactet Cloud Service and any other services that Tactet provides for use with the Software.

"Service Agreement" means the Tactet Terms of Service, available at https://tactet.com/legal/terms.html, as updated by Tactet from time to time, or any separate written agreement between you and Tactet governing your use of the Tactet Services.

"Software" means the version of the Tactet Agent Server with which this Agreement is provided, including the software Tactet makes available through GitHub, the Python Package Index ("PyPI"), or otherwise distributes as the "tactet" Python package, in source or built form, together with the user interface, Documentation, and other files included in that distribution.

References to the "Tactet Agent Server" mean the Software or a running instance of it.

Third-party software and any Tactet component expressly identified as being provided under a separate license are governed by their respective licenses and are not part of the Software for purposes of the license grant in Section 2. A list of such third-party software and the applicable licenses is provided in the NOTICE or THIRD_PARTY_LICENSES file included with the Software.

## 2. License Grant and Term

Subject to this Agreement and the Service Agreement, Tactet grants you a limited, non-exclusive, non-transferable, and non-sublicensable license, except as expressly permitted by Section 3, to download, clone, install, copy as reasonably necessary for authorized deployment and backup, and run unmodified copies of the Software solely for your own evaluation or business purposes and only for the Intended Use.

Agents operated under this Agreement may provide functionality to your employees, contractors, Affiliates, customers, end users, website visitors, or other users of your products or services.

Ordinary installation, configuration, packaging, containerization, compilation, debugging, profiling, and observability activities that do not alter the functionality or contents of the Software and do not circumvent any restriction of this Agreement do not constitute modification of the Software.

Running or operating the Software requires Authorization and valid authorization to use the applicable Tactet Services under the Service Agreement. No right is granted to run or operate the Software without both forms of authorization.

This Agreement is effective upon your acceptance and continues until terminated in accordance with Section 9.

Each future version of the Software is governed by the license agreement accompanying or otherwise designated by Tactet for that version.

## 3. Employees, Affiliates, Contractors, and Internal Deployment

You may make the Software available to your employees and may permit your Affiliates and contractors to install, access, copy as reasonably necessary for authorized deployment, run, or operate the Software on your behalf, provided that:

(a) such use is solely for your purposes and within the Intended Use;

(b) your Affiliates and contractors acquire no independent right to use the Software for their own purposes;

(c) they do not distribute or make the Software available to any other person or entity except as expressly permitted by this Agreement; and

(d) you remain responsible for their compliance with this Agreement.

You may copy and make the Software available within your organization through internal package repositories, artifact repositories, source repositories, container registries, deployment systems, backup systems, and similar internal infrastructure solely as reasonably necessary for authorized installation, deployment, operation, testing, and backup under this Agreement.

Access to such internal copies must be limited to Authorized Users and other personnel authorized to use the Software under this Agreement.

## 4. Restrictions

Except as expressly permitted by this Agreement, you may not, directly or indirectly:

(a) run or operate the Software without Authorization;

(b) modify, adapt, translate, alter, patch, or create derivative works of the Software, whether or not the modified Software is distributed;

(c) distribute, publish, sublicense, sell, lease, rent, transfer, repackage, provide, disclose, host, upload, post, or otherwise make the Software or its source code available to any third party, except as expressly permitted by Section 3 or to the extent independently permitted under the GitHub Terms;

(d) remove, disable, bypass, circumvent, interfere with, suppress, misdirect, simulate, emulate, replace, or undermine any License Key mechanism, Authorization process, usage control, required communication with Tactet-Controlled Systems, or other technical restriction governing authorized operation of the Software;

(e) access or invoke the Tactet Cloud Service APIs directly except where Tactet expressly authorizes such access. Except as expressly authorized, interactions with the Tactet Services must be made through the Tactet Agent Server;

(f) configure or operate the Software with TACTET_WHERE_URL, or any successor configuration setting used to identify the Tactet Cloud Service endpoint, specifying an endpoint other than a Tactet-authorized endpoint whose hostname is tactet.com, a subdomain of tactet.com, or another domain that Tactet designates in the Documentation or in writing;

(g) use the Software to provide, enable, or support any service in which persons or entities other than Authorized Users may submit, publish, list, provide, or otherwise contribute Agents or Agent Descriptions for discovery, search, selection, execution, or use by other persons or entities;

(h) use the Software or its source code as a basis to copy, reproduce, derive, or create a substitute or competing implementation of the Tactet Agent Server or Tactet Cloud Service;

(i) remove, obscure, or alter any copyright, license, patent, trademark, attribution, proprietary, or other legal notice contained in the Software;

(j) rename, relabel, rebrand, or present the Software as another product, package, project, or service;

(k) represent that you own, developed, maintain, license, sponsor, officially distribute, or are otherwise the source of the Software;

(l) share License Keys with any person other than Authorized Users, or use a License Key issued to another person or entity; or

(m) use the Software in violation of applicable law or the Service Agreement.

For purposes of Section 4(g), a person or entity does not become an Authorized User merely by agreeing to terms governing the submission, publication, listing, provision, or contribution of Agents or Agent Descriptions to a service you provide.

For clarity, Tactet does not grant under this Agreement any right to use the Software to provide or support a service in which unrelated third parties contribute Agents or Agent Descriptions for discovery, search, selection, execution, or use by others. Tactet reserves that use of the Software to itself.

This Agreement does not prohibit you from using the Software behind your own website, application, chat application, or internal systems to provide functionality to your customers, users, or other persons, provided that the Agents and Agent Descriptions used with the Software are created by Authorized Users.

Nothing in this Agreement restricts Agents from accessing external systems, APIs, databases, models, or other services that they are otherwise authorized to access. Section 4(f) applies specifically to the Tactet Cloud Service endpoint used by the Tactet Agent Server.

You acknowledge that the License Key and Authorization mechanisms, and the required communications with Tactet-Controlled Systems, are technological measures that effectively control access to and use of the Software.

Tactet may verify your compliance with this Agreement through the Authorization mechanism and, on reasonable written request not more than once in any twelve-month period, may require you to certify your compliance in writing.

## 5. Authorization, Communications with Tactet, and Data

The Software is designed to operate only while Authorized. To obtain and maintain Authorization, the Software communicates with Tactet-Controlled Systems and transmits the License Key, an instance identifier derived from the host name of the system running the Software, and the Software version. Tactet's collection and handling of personal information is described in the Tactet Privacy Policy at https://tactet.com/legal/privacy.html.

You consent to these communications and acknowledge that the Software will not run, or will cease to run, if such communications cannot be completed or if Authorization is not granted, expires, or is suspended or revoked.

Tactet may suspend or revoke Authorization at any time if Tactet reasonably believes that you are in breach of this Agreement or the Service Agreement, or if your access to the Tactet Services is suspended or terminated.

You are responsible for maintaining the confidentiality of your License Keys and for all use of the Software under them.

## 6. Public Source Availability and Distribution

Tactet may make the source code of the Software available through a public repository on GitHub and may distribute the Software through PyPI or other public package indexes or distribution channels.

Nothing in this Agreement is intended to restrict rights independently granted under the GitHub Terms.

Distribution through PyPI or another package index or distribution channel is a method of making the Software available and does not itself grant any right to modify, adapt, create derivative works from, redistribute, publish, mirror, repackage, rebrand, sublicense, or otherwise exploit the Software or its source code.

Except for rights independently granted under the GitHub Terms where applicable, Tactet grants no right under this Agreement to modify, adapt, create derivative works from, redistribute, publish, mirror, repackage, rebrand, or otherwise exploit the Software or its source code.

Public availability of the Software or its source code, or the creation or possession of a clone, fork, downloaded package, source distribution, built distribution, archive, or other copy, does not by itself grant any right from Tactet to:

(a) modify, adapt, or create derivative works of the Software;

(b) redistribute, publish, mirror, host, upload, or otherwise make the Software or its source code available, except as expressly permitted by this Agreement or, where applicable, independently permitted under the GitHub Terms;

(c) extract the Software and publish it as another source-code project, package, repository, or distribution;

(d) rename, relabel, repackage, or rebrand the Software;

(e) represent any repository, fork, or copy as an independent, official, authorized, endorsed, or separately maintained version of the Software;

(f) grant or represent that you grant any License Key, Authorization, subscription, service access, or right to operate the Software;

(g) operate the Software except as expressly authorized under this Agreement; or

(h) exercise rights under Tactet's patents, trademarks, or other intellectual property except as expressly provided by this Agreement or applicable law.

A clone, fork, downloaded package, source distribution, built distribution, archive, copy, or other reproduction does not confer any ownership interest in the Software and does not make the person controlling that copy an official Tactet distributor, developer, maintainer, representative, partner, sponsor, or affiliate.

Nothing in this Agreement requires Tactet to make or to continue to make the Software or its source code publicly available through GitHub, PyPI, or any other public distribution channel.

## 7. No Contributions; Submissions and Feedback

Tactet does not accept contributions to the Software. You should not submit pull requests, patches, code, documentation, or other materials for inclusion in the Software, and Tactet has no obligation to review, accept, respond to, or return any such submission.

If you nonetheless submit or make available to Tactet any code, documentation, fix, suggestion, idea, feedback, comment, or other material relating to the Software or the Tactet Services (a "Submission"), then:

(a) you represent that you have all rights necessary to make the Submission and that the Submission does not infringe or misappropriate any third-party right and is not subject to license terms that would impose obligations on Tactet;

(b) you grant Tactet a perpetual, irrevocable, worldwide, non-exclusive, royalty-free, fully paid-up, transferable, and sublicensable license, including under any patent or other intellectual property rights you own or control that would be infringed by the Submission, to use, reproduce, modify, prepare derivative works of, distribute, publicly perform, publicly display, sell, offer for sale, import, and otherwise exploit the Submission and any derivative works of it for any purpose, without attribution, notice, or compensation;

(c) to the extent permitted by applicable law, you waive and agree not to assert any moral rights in the Submission; and

(d) the Submission is provided without warranty of any kind, and Tactet assumes no obligation of confidentiality with respect to it.

Nothing in this Section grants you any right to modify the Software.

## 8. Ownership and Intellectual Property

The Software is proprietary software and is licensed, not sold.

Tactet retains all right, title, and interest in and to the Software and all copyrights, patents, patent applications, trademarks, and other intellectual property and proprietary rights relating to the Software, except for rights expressly identified as belonging to third parties.

Public availability of the Software or its source code, including through GitHub, PyPI, or another public distribution channel, and creation or possession of a clone, fork, downloaded package, source distribution, built distribution, archive, or other copy, does not transfer ownership of the Software or grant rights beyond those expressly provided by this Agreement, independently granted under the GitHub Terms where applicable, or provided by applicable law.

Except for the limited rights expressly granted by this Agreement, all rights are reserved.

Nothing in this Agreement grants any express license under any Tactet patent or patent application.

To the extent, if any, that applicable law gives rise to patent rights solely as a consequence of Tactet's express authorization to operate the specific, unmodified Software, any such rights are limited solely to that authorized operation.

No other patent rights are granted. In particular, no patent rights are granted to make, have made, modify, implement, reimplement, reproduce the functionality of, or create any substitute or competing implementation, system, service, or technology covered by a Tactet patent or patent application.

Public availability of the Software through GitHub, PyPI, or any other public distribution channel, and any rights independently arising under the GitHub Terms, do not constitute a patent license from Tactet except to the extent, if any, required by applicable law.

Tactet otherwise reserves all rights and remedies under its patents and patent applications.

No rights are granted to use any Tactet name, trademark, service mark, logo, domain name, product name, trade dress, or other brand feature except as reasonably necessary to identify genuine Tactet Software accurately.

Such use may not state or imply that any person, repository, fork, distribution, product, or service is created by, maintained by, sponsored by, endorsed by, affiliated with, or specially authorized by Tactet unless Tactet has expressly authorized that relationship.

## 9. Termination

All rights granted to you by Tactet under this Agreement terminate automatically when your authorization to use the applicable Tactet Services under the Service Agreement terminates.

Any violation of Section 4 constitutes a material breach of this Agreement and automatically terminates all rights granted to you by Tactet under this Agreement.

Tactet may terminate your rights under this Agreement for any other material breach, and may terminate this Agreement upon notice if Tactet discontinues the Software.

Upon termination, you must immediately cease installing, running, operating, copying, and otherwise using the Software and destroy or delete all copies of the Software in your possession or control, except:

(a) copies whose continued existence results solely from rights independently granted under the GitHub Terms;

(b) copies retained automatically in routine backup or archival systems that cannot reasonably be deleted, provided that such copies are not accessed or used except as required by law or for restoration of data unrelated to continued use of the Software; and

(c) copies whose retention is required by applicable law.

Termination of rights granted by Tactet under this Agreement does not purport to terminate rights independently granted under the GitHub Terms.

Sections 1, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 18, 19, 20, 21, and 22, and any other provisions that by their nature should survive, survive termination to the extent applicable.

## 10. Indemnification

You will defend, indemnify, and hold harmless Tactet, its Affiliates, and their respective officers, directors, employees, contractors, and agents from and against any and all third-party claims, demands, suits, and proceedings, and all resulting damages, losses, liabilities, judgments, settlements, costs, and expenses (including reasonable attorneys' fees), arising out of or relating to:

(a) any Agent, Agent Description, prompt, data, content, or other material created, submitted, used, or operated by you or on your behalf with the Software, including any actual or alleged infringement or misappropriation of a third party's rights by any of the foregoing;

(b) your use of the Software in violation of applicable law; or

(c) your breach of this Agreement or the Service Agreement.

Tactet will give you prompt written notice of any claim for which it seeks indemnification (provided that failure to give prompt notice relieves you of your obligations only to the extent you are materially prejudiced), will permit you to control the defense and settlement of the claim, and will reasonably cooperate at your expense. You may not settle any claim in a manner that imposes any obligation or liability on Tactet, or that admits fault on Tactet's behalf, without Tactet's prior written consent. Tactet may participate in the defense with counsel of its own choosing at its own expense.

## 11. No Warranty; No Support; High-Risk Activities; Agent Outputs

THE SOFTWARE IS PROVIDED "AS IS" AND "AS AVAILABLE" WITHOUT WARRANTY OF ANY KIND, WHETHER EXPRESS, IMPLIED, OR STATUTORY, INCLUDING WITHOUT LIMITATION WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, TITLE, AND NON-INFRINGEMENT, AND ANY WARRANTIES ARISING FROM COURSE OF DEALING, USAGE, OR TRADE.

TACTET DOES NOT WARRANT THAT THE SOFTWARE WILL BE ERROR-FREE, UNINTERRUPTED, SECURE, OR SUITABLE FOR ANY PARTICULAR PURPOSE, OR THAT AUTHORIZATION WILL BE AVAILABLE AT ANY PARTICULAR TIME.

THERE IS NO WARRANTY AGAINST INTERFERENCE WITH YOUR ENJOYMENT OF THE SOFTWARE OR AGAINST INFRINGEMENT.

TACTET HAS NO OBLIGATION UNDER THIS AGREEMENT TO PROVIDE MAINTENANCE, SUPPORT, UPDATES, OR UPGRADES. ANY SUCH SERVICES ARE PROVIDED ONLY IF AND AS SET OUT IN THE SERVICE AGREEMENT.

THE SOFTWARE IS NOT DESIGNED, INTENDED, OR LICENSED FOR USE IN ANY ENVIRONMENT IN WHICH THE FAILURE OF THE SOFTWARE COULD LEAD TO DEATH, PERSONAL INJURY, OR SEVERE PHYSICAL, PROPERTY, OR ENVIRONMENTAL DAMAGE, INCLUDING WITHOUT LIMITATION THE OPERATION OF NUCLEAR FACILITIES, AIRCRAFT NAVIGATION OR COMMUNICATION SYSTEMS, AIR TRAFFIC CONTROL, LIFE SUPPORT, OR WEAPONS SYSTEMS ("HIGH-RISK ACTIVITIES"). TACTET DISCLAIMS ANY EXPRESS OR IMPLIED WARRANTY OF FITNESS FOR HIGH-RISK ACTIVITIES.

TACTET DOES NOT WARRANT THE ACCURACY, COMPLETENESS, RELIABILITY, OR SUITABILITY OF ANY OUTPUT, ACTION, DECISION, OR RESULT PRODUCED BY ANY AGENT OR BY THE SOFTWARE. YOU ARE SOLELY RESPONSIBLE FOR EVALUATING, AND WHERE APPROPRIATE FOR HUMAN REVIEW OF, SUCH OUTPUTS BEFORE RELYING ON THEM.

## 12. Limitation of Liability

TO THE MAXIMUM EXTENT PERMITTED BY LAW, TACTET SHALL NOT BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, CONSEQUENTIAL, EXEMPLARY, OR PUNITIVE DAMAGES, OR FOR ANY LOSS OF PROFITS, REVENUE, BUSINESS, GOODWILL, DATA, OR USE, OR FOR THE COST OF PROCURING SUBSTITUTE GOODS OR SERVICES, ARISING OUT OF OR RELATING TO THE SOFTWARE OR THIS AGREEMENT, EVEN IF TACTET HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH DAMAGES.

TO THE MAXIMUM EXTENT PERMITTED BY LAW, TACTET'S TOTAL AGGREGATE LIABILITY ARISING OUT OF OR RELATING TO THE SOFTWARE OR THIS AGREEMENT SHALL NOT EXCEED THE AMOUNTS PAID BY YOU TO TACTET FOR THE SOFTWARE OR THE TACTET SERVICES USED WITH THE SOFTWARE DURING THE TWELVE MONTHS PRECEDING THE EVENT GIVING RISE TO THE CLAIM.

THE LIMITATIONS IN THIS SECTION APPLY REGARDLESS OF THE THEORY OF LIABILITY (CONTRACT, TORT, STATUTE, OR OTHERWISE) AND EVEN IF ANY REMEDY FAILS OF ITS ESSENTIAL PURPOSE. THEY DO NOT APPLY TO LIABILITY THAT CANNOT BE LIMITED OR EXCLUDED UNDER APPLICABLE LAW.

## 13. Equitable Relief

You acknowledge that unauthorized modification, copying, distribution, disclosure, circumvention, use, or exploitation of the Software may cause Tactet irreparable harm for which monetary damages may be an inadequate remedy.

Tactet may seek injunctive or other equitable relief for an actual or threatened violation of this Agreement, in addition to any other remedies available at law or in equity, and, to the extent permitted by law, without the necessity of posting a bond or proving actual damages.

## 14. Governing Law; Venue; Jury Trial and Class Action Waivers

This Agreement is governed by the laws of the Commonwealth of Virginia, without regard to its conflict-of-laws principles. The United Nations Convention on Contracts for the International Sale of Goods does not apply to this Agreement.

ANY DISPUTE ARISING OUT OF OR RELATING TO THIS AGREEMENT OR THE SOFTWARE SHALL BE SUBJECT TO THE EXCLUSIVE JURISDICTION AND VENUE OF THE STATE AND FEDERAL COURTS LOCATED IN THE COMMONWEALTH OF VIRGINIA, AND YOU AND TACTET CONSENT TO THE PERSONAL JURISDICTION OF THOSE COURTS. Notwithstanding the foregoing, Tactet may seek equitable relief under Section 13 in any court of competent jurisdiction.

TO THE MAXIMUM EXTENT PERMITTED BY LAW, YOU AND TACTET EACH KNOWINGLY, VOLUNTARILY, AND INTENTIONALLY WAIVE ANY RIGHT TO A TRIAL BY JURY IN ANY ACTION OR PROCEEDING ARISING OUT OF OR RELATING TO THIS AGREEMENT OR THE SOFTWARE.

TO THE MAXIMUM EXTENT PERMITTED BY LAW, ANY DISPUTE ARISING OUT OF OR RELATING TO THIS AGREEMENT OR THE SOFTWARE MUST BE BROUGHT IN A PARTY'S INDIVIDUAL CAPACITY AND NOT AS A PLAINTIFF OR CLASS MEMBER IN ANY PURPORTED CLASS, COLLECTIVE, CONSOLIDATED, OR REPRESENTATIVE PROCEEDING, AND NO CLAIM MAY BE CONSOLIDATED WITH THE CLAIMS OF ANY OTHER PERSON OR ENTITY. IF THIS CLASS ACTION WAIVER IS FOUND UNENFORCEABLE AS TO A PARTICULAR CLAIM OR REQUEST FOR RELIEF, THEN THAT CLAIM OR REQUEST (AND ONLY THAT CLAIM OR REQUEST) SHALL BE SEVERED, AND THE REMAINDER OF THIS SECTION SHALL CONTINUE TO APPLY.

## 15. Export Control and Sanctions

The Software may be subject to U.S. export control and economic sanctions laws and regulations, including the Export Administration Regulations and regulations administered by the Office of Foreign Assets Control, and to the export and import laws of other jurisdictions. You will comply with all such laws. You represent that you are not, and are not acting on behalf of, any person or entity that is (a) located, organized, or ordinarily resident in a country or territory that is the subject of comprehensive U.S. sanctions, or (b) identified on any U.S. government restricted-party list. You will not export, re-export, transfer, or use the Software in violation of such laws or for any purpose prohibited by them.

## 16. U.S. Government End Users

The Software is "commercial computer software" and "commercial computer software documentation" as those terms are used in 48 C.F.R. 12.212 and 48 C.F.R. 227.7202. If you are a U.S. Government agency or contractor acquiring the Software on behalf of the U.S. Government, the Software is licensed to you only with the rights set out in this Agreement, consistent with 48 C.F.R. 12.212 and 48 C.F.R. 227.7202-1 through 227.7202-4, as applicable.

## 17. Consumers and Non-Waivable Rights

Nothing in this Agreement excludes, limits, or waives any right or remedy that cannot be excluded, limited, or waived under applicable law, including mandatory consumer-protection laws that apply to you. To the extent any such law applies, the disclaimers, limitations, waivers, and venue provisions in this Agreement apply only to the maximum extent permitted by that law.

## 18. Relationship to Tactet Services and Other Agreements

This Agreement governs your rights to download, copy, install, and use the Software.

The Software may be used only in connection with your authorized use of the Tactet Services under the Service Agreement. Your use of the Software must comply with this Agreement and the Service Agreement.

Your use of the Tactet Services is governed by the Service Agreement. Tactet's collection and handling of personal information is described in the Tactet Privacy Policy referenced in Section 5.

If a separate written agreement signed by both you and Tactet expressly governs the Software or the Tactet Services and conflicts with this Agreement, the separate written agreement controls to the extent of the conflict. Subject to that, in the event of a conflict between this Agreement and the Service Agreement, this Agreement controls with respect to the Software and the Service Agreement controls with respect to the Tactet Services.

Subject to the foregoing, this Agreement constitutes the entire agreement between you and Tactet concerning the licensing and use of the Software and supersedes all prior or contemporaneous agreements, proposals, and communications, written or oral, concerning that subject.

## 19. Amendments and Future Versions

Tactet may update this Agreement by designating a revised license agreement for any subsequent version of the Software. The revised agreement governs that version and later versions; it does not retroactively change the terms applicable to versions you obtained under a prior agreement. No other amendment or modification of this Agreement is effective unless in writing and signed by an authorized representative of Tactet.

## 20. Assignment and No Waiver

YOU MAY NOT ASSIGN OR TRANSFER THIS AGREEMENT OR ANY RIGHTS GRANTED UNDER IT, WHETHER BY OPERATION OF LAW, MERGER, CHANGE OF CONTROL, OR OTHERWISE, WITHOUT TACTET'S PRIOR WRITTEN CONSENT. ANY ATTEMPTED ASSIGNMENT OR TRANSFER IN VIOLATION OF THIS SECTION IS VOID.

Tactet may assign this Agreement, in whole or in part, without your consent, including in connection with a merger, acquisition, corporate reorganization, or sale of all or substantially all of the assets or business relating to the Software.

Failure or delay by Tactet in enforcing any provision of this Agreement does not waive Tactet's right to enforce that provision or any other provision later. Any waiver must be in writing and signed by Tactet to be effective.

## 21. Notices

Notices to Tactet under this Agreement must be sent by email to info@tactet.com with the subject line "Legal Notice." Tactet will provide legal notices to you by email to the address associated with your Tactet account or License Key, and may additionally post notices through the Tactet Services, the Documentation, or the public repository for the Software.

## 22. General

This Agreement is for the sole benefit of you and Tactet and their respective permitted successors and assigns, and nothing in it confers any right, benefit, or remedy on any third party.

You and Tactet are independent contractors, and nothing in this Agreement creates any partnership, joint venture, agency, franchise, or employment relationship.

If any provision of this Agreement is held invalid, illegal, or unenforceable, that provision will be enforced to the maximum extent permitted by law, and the remaining provisions will remain in full force and effect.

Section headings are for convenience only and do not affect interpretation. The words "including" and "include" mean "including without limitation." This Agreement will not be construed against either party as the drafter.

This Agreement is written in English. Any translation is provided for convenience only, and the English version controls in the event of any conflict.

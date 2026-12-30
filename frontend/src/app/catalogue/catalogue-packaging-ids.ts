// Each entry points to a catalogue UUID. An A-number alone can identify several releases.
export const saratovPackagingIds = {
  a10: 'cfe445d8-a363-4d3f-b363-08e891fec263',
  a11: 'ab201d06-1a4d-4232-9360-4e37ef4a3646',
  a12: '57f7aa6e-4f73-4065-b57e-3337055dc447',
  a13: '8fbb247a-0763-4d26-9591-d9e58187fba0',
  a14: 'e0043d18-c72a-4bcb-a22f-f926ba51afbd',
  'a15-electric': 'f03f1fbc-69ad-4ace-8166-5b9f8b613b7f',
  a15: '3a09931a-9b95-44d8-8494-bedf32a4c0e4',
  a16: '2ac92f8e-c15d-42f3-819a-dd954c1769af',
  a17: '5073811c-2749-4c38-ab59-7e6561868966',
  a18: '8bda3b30-b1ad-44dd-8489-fb0968468ffa',
  a19: 'e11a1fd9-c970-4bd4-8af3-9461d496f158',
  a20: 'bda9fc22-47f8-46c2-b592-976b3276321a',
  a21: '260d118c-4fbb-443f-8488-a24228521e8e',
  a22: 'ae41602b-2597-4701-a7b4-d299d8d7e6b9',
  a23: 'ee5b337b-31d9-4624-ba45-e6627e65f5ec',
  a24: '8e131fde-2401-4a1d-9f90-365809992471',
  a25: 'f41ada15-7af8-454f-a6d9-445ae3b0ce2a',
  a26: 'fd4d4632-062c-4d33-b85f-172013d6d452',
  a27: '146c70fa-0249-4dbf-b397-39a56e52d218',
  a3: '0898b923-0941-49cf-95fe-582f4a3aac1e',
  a31: 'c547338c-e9aa-46a8-a7e4-4756af4518ab',
  a32: '008b4200-ca9d-43d6-b213-3ba8bf4bb1fc',
  a34: 'cef586aa-4564-41b8-8b01-53b0b5be0c35',
  a35: '893ca037-b9cd-47cd-bab9-9ab96851b6fe',
  a36: 'e231f01b-7312-4ccd-b19f-1d64d4ba7dcd',
  a37: '7bb1393d-421d-4ea0-a57a-1d19f0766d80',
  a38: '93ef9c89-1ff8-42a2-8fad-07849a91ccc1',
  a39: '8cf75bb9-476f-4d5f-9c5b-99dd58ccb985',
  a4: '01606bcd-5316-481c-b1f4-a6794d1d3606',
  a40: 'b0297de1-2219-49c3-a95e-ba1206d7bf24',
  a41: 'cd88b9a4-8ac6-4f35-a850-faccb92958a7',
  a42: '20db1c3f-a635-4aaf-9d60-bf2c1adad322',
  a5: '205c8c0b-ae8a-4574-aec4-0cc7602a7bf3',
  a6: 'd1ebc6f4-8cd8-40e5-b7f5-6f77130c26d7',
  a7: 'cbffb2b6-feed-4a0a-8eca-b218b0460dca',
  a8: 'a349bb9a-6491-406f-b91e-a7ffb6778fd2',
  a9: 'aaedbab6-7533-4d26-827d-7312c9e98d43',
  bizon: '35a52b22-fb6e-4836-bc1f-23981cc677cb',
  disa: 'fea677a9-ba02-4b3e-85f1-e602ba100650',
  dnepr2: '07a12767-1efe-4e71-8995-c86e579c0fed',
  'gaz-a': '7d72bd76-cdc3-4f3b-a40e-e4977c35e1ad',
  'gaz2705-combi': 'b965e337-b547-41b6-a107-556d5491ca0d',
  'gaz2705-fire': 'aba7a438-cdbe-454b-bc53-528c1405120c',
  gaz2705: '78076223-b06a-4464-bb43-9a223c9a3f93',
  gaz3221: '9cc721b6-4a92-4ed4-a1e8-959cd5a69fca',
  gaz32213: 'bc50596f-17b9-46da-9b8a-6f39e8ccde1d',
  gaz32214: 'cf0a1f7e-f491-4acb-879c-e2e7893be652',
  gaz704: 'b10e86e1-4b17-41d5-9343-e4ec3d14dc8f',
  kp248: 'fd6617e1-2012-4e9d-a2b0-25427d09a306',
  m2141: '79c236b7-f960-49a2-9412-0902d0efab02',
  skif: '3a597ae5-7e35-457c-b7c8-d28bab814b80',
  t1: 'e91550cb-f7e5-4c61-ba46-5ad3111f0369',
  t2: 'f4403b2f-917a-4aa3-ab0f-c1ff6d036dac',
  v2108: 'ba387050-31a8-4cfc-8cfa-e0f47f8bb36f',
  v2109: '42a408dd-d1e5-446e-b5ef-1ba124792742',
  v21099: '0ffdb744-d5c8-4dd6-83e9-6b89f955e9c2',
  v2110: 'ed4b6aef-7195-4c2c-b08e-70bbfee77205',
  v2112: '2d9578ce-ec5f-441a-8920-baadc2fd9bfb',
  v21213: '0ab27105-e9b2-4142-8db1-8954a8aacf5b',
} as const;

// The early printed A numbers differ from the later catalogue numbers.
// Bind by catalogue identity so that patrol and Izhevsk editions remain separate.
export const moskvich408 = 'b5cab3c2-412e-460e-accf-e8378aa629f2';
export const moskvich412 = '3aed2932-abcf-4024-9c92-7ea9457eac96';

const ids = new Set<string>([...Object.values(saratovPackagingIds), moskvich408, moskvich412]);

export function hasPackagingGuide(id: string): boolean {
  return ids.has(id);
}

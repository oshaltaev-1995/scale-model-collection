"""Checksum-pinned public media registry for the reviewed Saratov cohort.

This is deliberately item-specific because the historical Saratov lineage has no Catalogue
series FK. Membership never propagates to cross-series items that share an illustration target.
"""

from types import MappingProxyType
from uuid import UUID

PUBLIC_SARATOV_COHORT_VERSION = "saratov-complete-reviewed-cohort-v1"
PUBLIC_SARATOV_MEDIA_CHECKSUMS = MappingProxyType(
    {
        UUID("008b4200-ca9d-43d6-b213-3ba8bf4bb1fc"): bytes.fromhex(
            "ec71c59b60e46dc8ff16e3d96017b2cfffcc46d8db7ed42b56d96334285ae958"
        ),
        UUID("01606bcd-5316-481c-b1f4-a6794d1d3606"): bytes.fromhex(
            "d7b0d21998df07702f5f1eb1a5125fb1d66ffd33d63531674ad1370733388838"
        ),
        UUID("0898b923-0941-49cf-95fe-582f4a3aac1e"): bytes.fromhex(
            "d1087e321be0efcc12a6ee9125f9e745f5bbaa4dc2a74470b0860616ebbe8b41"
        ),
        UUID("0ab27105-e9b2-4142-8db1-8954a8aacf5b"): bytes.fromhex(
            "64388c073af396cc316a7dc28a4597348fc9010f39613e8c6d28f8dfbabcb863"
        ),
        UUID("0ffdb744-d5c8-4dd6-83e9-6b89f955e9c2"): bytes.fromhex(
            "6669b76a2d45963c17387661176efe206c19154b6c821f13a0dd39c4e56e666e"
        ),
        UUID("146c70fa-0249-4dbf-b397-39a56e52d218"): bytes.fromhex(
            "81d28e197724c7eba94873e04b347afb89922bb5de46b927c8c0988df5b91f87"
        ),
        UUID("205c8c0b-ae8a-4574-aec4-0cc7602a7bf3"): bytes.fromhex(
            "2a5f6e3c8a759cc92f369594c5128c0fba768dd1f25b16888f1f1e875da0f16c"
        ),
        UUID("20db1c3f-a635-4aaf-9d60-bf2c1adad322"): bytes.fromhex(
            "5f2a1a6b3cc695c4b9279b4073047129746881ae22887517d52f19d7d45c026c"
        ),
        UUID("260d118c-4fbb-443f-8488-a24228521e8e"): bytes.fromhex(
            "e88e4f58435173cf3063d6a11697e7a32e667d92e09c97531bf1ce75b9c1ac21"
        ),
        UUID("2ac92f8e-c15d-42f3-819a-dd954c1769af"): bytes.fromhex(
            "8ff9bff81c4afd7c19979af7bdfc1607e2499475b0d140cb0e9b3b88604480c7"
        ),
        UUID("2d9578ce-ec5f-441a-8920-baadc2fd9bfb"): bytes.fromhex(
            "f695f7d4e2a990d34ff37d627ce9a497d436046fcc278e346f18c0e87524e5a8"
        ),
        UUID("35a52b22-fb6e-4836-bc1f-23981cc677cb"): bytes.fromhex(
            "3303c5d365b288877dbca85ac11e9946f8e42f7fc937d261e38ccd61995fed17"
        ),
        UUID("3a09931a-9b95-44d8-8494-bedf32a4c0e4"): bytes.fromhex(
            "c7c944e437dbacaf9d740c9cb634395052b0d3e10fbfbf5dcc7b6a3e40f8cfc9"
        ),
        UUID("3aed2932-abcf-4024-9c92-7ea9457eac96"): bytes.fromhex(
            "d7322e12b1f8740ab149eae96635c311186c30484c24d2ed7c7c2d2228a858c0"
        ),
        UUID("42a408dd-d1e5-446e-b5ef-1ba124792742"): bytes.fromhex(
            "a5647136229ad5e5a6c6004ed93331128c0ff14160d853cc7008e27955290b73"
        ),
        UUID("5073811c-2749-4c38-ab59-7e6561868966"): bytes.fromhex(
            "876b4920b8531d92c821c930b6dd630a83164dd0de07229872ba16df9ba6d890"
        ),
        UUID("57f7aa6e-4f73-4065-b57e-3337055dc447"): bytes.fromhex(
            "bf919f50f403892bb13fb80368be2c61957b7a7632603f60187b86346fe36c92"
        ),
        UUID("78076223-b06a-4464-bb43-9a223c9a3f93"): bytes.fromhex(
            "4cee8113f8a689819a2a847bd07324942b23a289ae64be947d6cb08b69351737"
        ),
        UUID("79c236b7-f960-49a2-9412-0902d0efab02"): bytes.fromhex(
            "d396e3fb71230dcebc2a1a7f96803537e6d78499723a8c2bc498a98292bc8282"
        ),
        UUID("7bb1393d-421d-4ea0-a57a-1d19f0766d80"): bytes.fromhex(
            "0021ba5eb5066c6709c95bca6870d403cb8bec915dae70c65e66f8f0571935f6"
        ),
        UUID("7d72bd76-cdc3-4f3b-a40e-e4977c35e1ad"): bytes.fromhex(
            "b766dd5fc2887fa40b3810c45881c5ccd0ad88aaff520b55da194da4f3f17e74"
        ),
        UUID("893ca037-b9cd-47cd-bab9-9ab96851b6fe"): bytes.fromhex(
            "535d30d89c9db1de6e2fbe6d09877572a44816b02e40cb856fd7f2e9d9cff77b"
        ),
        UUID("8bda3b30-b1ad-44dd-8489-fb0968468ffa"): bytes.fromhex(
            "9aa3731f615d55f69444c2ae5e35c394b056ff927d5eb18dc415c438f0336317"
        ),
        UUID("8cf75bb9-476f-4d5f-9c5b-99dd58ccb985"): bytes.fromhex(
            "5ec8ea128c85de6a512b721ee7a29a692089a4d5e2c92bc6145721fad99cc37f"
        ),
        UUID("8e131fde-2401-4a1d-9f90-365809992471"): bytes.fromhex(
            "c2e7b74dfd8ec2ac619a7600996506d74e44d6efb9fd3666ea5af10182f567f4"
        ),
        UUID("8fbb247a-0763-4d26-9591-d9e58187fba0"): bytes.fromhex(
            "0f679886927fc25c8166cf866c85057d285a122705599b426117285714c01c50"
        ),
        UUID("93ef9c89-1ff8-42a2-8fad-07849a91ccc1"): bytes.fromhex(
            "b24fd4d75a5c1c119045e2ebde2bca64a553c585d031fe5e56ff1b21677b612b"
        ),
        UUID("a349bb9a-6491-406f-b91e-a7ffb6778fd2"): bytes.fromhex(
            "fee0f322267db7a1a758ad77f14f091650856c7eb70ea650b14f60e5c1f9c06a"
        ),
        UUID("aaedbab6-7533-4d26-827d-7312c9e98d43"): bytes.fromhex(
            "61d3b34315a99d693c5bbc0dc54f36068a890a6cc2ed2a47c475f3aa5dbeaf52"
        ),
        UUID("ab201d06-1a4d-4232-9360-4e37ef4a3646"): bytes.fromhex(
            "950d1438bba5c199d11cbe306bdb0fac2b1e2f75813e7139eb3646364ee47342"
        ),
        UUID("ae41602b-2597-4701-a7b4-d299d8d7e6b9"): bytes.fromhex(
            "7258b3d2c094485df7131d804ddf276dbc459d51e5274b0bcc1f83b9a60015c3"
        ),
        UUID("b0297de1-2219-49c3-a95e-ba1206d7bf24"): bytes.fromhex(
            "3c83bb3745299ef4797f7887ca9647eb50dfe597318d8d1b82f741742dc8d1ed"
        ),
        UUID("b5cab3c2-412e-460e-accf-e8378aa629f2"): bytes.fromhex(
            "d53c40eec7908003b571b2ad96df55bc0048018f3421c570b156c918bb4c289e"
        ),
        UUID("b965e337-b547-41b6-a107-556d5491ca0d"): bytes.fromhex(
            "50bd81e6d7f96efa98e8662f9acc8913cebc663a1bcd3d9be075a49588f32d7a"
        ),
        UUID("ba387050-31a8-4cfc-8cfa-e0f47f8bb36f"): bytes.fromhex(
            "c876a106934e331eeec67cfe8ac6fb8d75be3601fa364d25e1595b5f12116b6e"
        ),
        UUID("bc50596f-17b9-46da-9b8a-6f39e8ccde1d"): bytes.fromhex(
            "13dcaed59d4ea08f5f2ec2a86748b8ccd6f0bbf83e81bc7f822f6cdb0e415f8f"
        ),
        UUID("bda9fc22-47f8-46c2-b592-976b3276321a"): bytes.fromhex(
            "40bcc6e718a391117ae8adf19771655d88ceaa9e85924644fce4143840c23763"
        ),
        UUID("c547338c-e9aa-46a8-a7e4-4756af4518ab"): bytes.fromhex(
            "3205ddd4abc693a406bc97ec2a0a24121912dbf04561356cf82a47afc27e3d45"
        ),
        UUID("cbffb2b6-feed-4a0a-8eca-b218b0460dca"): bytes.fromhex(
            "aa3918a87e66afbd3895c4601328c5a648872a644ce27844e41d21d04ddd07c5"
        ),
        UUID("cd88b9a4-8ac6-4f35-a850-faccb92958a7"): bytes.fromhex(
            "707a7ab2ca2c97083f3aa757ffc2ea6bcc233f5f3386ad7ae23e6fb06e49f081"
        ),
        UUID("cef586aa-4564-41b8-8b01-53b0b5be0c35"): bytes.fromhex(
            "9052c2e7cd2944dd4b53aeacc017def1878dda469ac45cdda07efef9a1faa51d"
        ),
        UUID("cf0a1f7e-f491-4acb-879c-e2e7893be652"): bytes.fromhex(
            "d6ac5034ef2058b89161a97ea7efde4727c1ed19d8bb13f2e84ed8dcd1d43d07"
        ),
        UUID("cfe445d8-a363-4d3f-b363-08e891fec263"): bytes.fromhex(
            "e4abadb2275f1fc3aea0b371a11bc1dae85649b98b0ed4d66803c9338383d680"
        ),
        UUID("d1ebc6f4-8cd8-40e5-b7f5-6f77130c26d7"): bytes.fromhex(
            "cb0afbb073f43de435c6c4d621d585ce00c33fd29be1ff7c16cb328842185061"
        ),
        UUID("e0043d18-c72a-4bcb-a22f-f926ba51afbd"): bytes.fromhex(
            "fc38ce8b42a15d0449193a8164b882a3b384ab84ffd476dbe79ddc28042fb378"
        ),
        UUID("e11a1fd9-c970-4bd4-8af3-9461d496f158"): bytes.fromhex(
            "af88f4e91d1197c559411d2467db5236b52cc8f7d490a6ea32eb89470113e84c"
        ),
        UUID("e231f01b-7312-4ccd-b19f-1d64d4ba7dcd"): bytes.fromhex(
            "0b230c663e404c915170d56f285732cfdf2faeed25e5aacbea3be510599fef0c"
        ),
        UUID("ed4b6aef-7195-4c2c-b08e-70bbfee77205"): bytes.fromhex(
            "fbc8a0bec3236201383463c9ea96bb82322509b37b9c6058a97f07ccfbc77465"
        ),
        UUID("ee5b337b-31d9-4624-ba45-e6627e65f5ec"): bytes.fromhex(
            "6a44d1a3038f95685b0c3fd4023c38b348a8db450a820ada5329f4f408d4a4cf"
        ),
        UUID("f41ada15-7af8-454f-a6d9-445ae3b0ce2a"): bytes.fromhex(
            "614219cfa8a29be4549d878989f04152a6a3d80b92076227b87b849114b0a586"
        ),
        UUID("fd4d4632-062c-4d33-b85f-172013d6d452"): bytes.fromhex(
            "d928f360d05739a68ce5840966bfc15052b053370b2d8f7c3a5924a61e987b50"
        ),
        UUID("fea677a9-ba02-4b3e-85f1-e602ba100650"): bytes.fromhex(
            "1fb92f5e03d06d0af9acbd8e911f0082169d4535b6fc18a51d0a69ae58418aa9"
        ),
    }
)

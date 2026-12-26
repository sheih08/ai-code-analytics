// Generated from the anonymized UC4 Demo snapshot using reporting.service.
const reports = {
  "all": {
    "summary": {
      "total_changes": 600,
      "ai_changes": 190,
      "human_changes": 300,
      "unknown_changes": 110,
      "ai_percentage": 31.7,
      "human_percentage": 50.0,
      "unknown_percentage": 18.3,
      "total_mr": 8,
      "incomplete_files": 0,
      "incomplete_mr": 0
    },
    "agents": [
      {
        "author_id": 101,
        "name": "Agent A",
        "changes": 100,
        "share_of_total": 16.7,
        "total_mr": 1
      },
      {
        "author_id": 102,
        "name": "Agent B",
        "changes": 90,
        "share_of_total": 15.0,
        "total_mr": 2
      }
    ],
    "merge_requests": [
      {
        "project_id": 7,
        "mr_id": 1,
        "author_id": 101,
        "created_at": "2026-12-14T16:48:18.636000Z",
        "merged_at": "2026-12-14T16:49:13.065000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 100,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 3,
        "author_id": 102,
        "created_at": "2026-12-14T17:03:37.409000Z",
        "merged_at": "2026-12-14T17:19:37.771000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 50,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 4,
        "author_id": 103,
        "created_at": "2026-12-14T17:03:58.597000Z",
        "merged_at": "2026-12-14T17:18:08.218000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 200,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 5,
        "author_id": 102,
        "created_at": "2026-12-14T17:04:10.638000Z",
        "merged_at": "2026-12-14T17:25:32.442000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 40,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 7,
        "author_id": 103,
        "created_at": "2026-12-14T17:07:43.038000Z",
        "merged_at": "2026-12-14T17:26:15.156000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 20,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "author_id": 104,
        "created_at": "2026-12-14T17:10:11.844000Z",
        "merged_at": "2026-12-14T17:25:12.629000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 80,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 9,
        "author_id": 105,
        "created_at": "2026-12-14T17:14:42.831000Z",
        "merged_at": "2026-12-14T17:20:09.186000Z",
        "web_url": null,
        "category": "unknown",
        "label_source": null,
        "changes": 50,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 10,
        "author_id": 105,
        "created_at": "2026-12-14T17:15:36.735000Z",
        "merged_at": "2026-12-14T17:25:43.125000Z",
        "web_url": null,
        "category": "unknown",
        "label_source": null,
        "changes": 60,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      }
    ],
    "files": [
      {
        "project_id": 7,
        "mr_id": 1,
        "path": "src/api.py",
        "additions": 80,
        "deletions": 20,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 3,
        "path": "tests/test_api.py",
        "additions": 40,
        "deletions": 10,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 4,
        "path": "src/file_4_1.py",
        "additions": 170,
        "deletions": 30,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 5,
        "path": "src/file_5_1.py",
        "additions": 0,
        "deletions": 40,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 7,
        "path": "src/api.py",
        "additions": 20,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "path": "src/file_8_1.py",
        "additions": 60,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "path": "tests/file_8_2.py",
        "additions": 20,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 9,
        "path": "src/file_9_1.py",
        "additions": 50,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 10,
        "path": "src/file_10_1.py",
        "additions": 60,
        "deletions": 0,
        "complete": true
      }
    ],
    "csv": "dataset_id,contract_version,labels_version,metric_version,status,project_id,mr_id,author_id,category,label_source,merged_at,release_tags,path,additions,deletions,complete,web_url,mr_complete,filters\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,1,101,ai,training,2026-12-14T16:49:13.065000Z,\"[\"\"v1\"\"]\",src/api.py,80,20,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,3,102,ai,training,2026-12-14T17:19:37.771000Z,\"[\"\"v1\"\"]\",tests/test_api.py,40,10,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,4,103,human,training,2026-12-14T17:18:08.218000Z,\"[\"\"v1\"\"]\",src/file_4_1.py,170,30,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,5,102,ai,training,2026-12-14T17:25:32.442000Z,\"[\"\"v2\"\"]\",src/file_5_1.py,0,40,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,7,103,human,training,2026-12-14T17:26:15.156000Z,\"[\"\"v2\"\"]\",src/api.py,20,0,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,8,104,human,training,2026-12-14T17:25:12.629000Z,\"[\"\"v2\"\"]\",src/file_8_1.py,60,0,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,8,104,human,training,2026-12-14T17:25:12.629000Z,\"[\"\"v2\"\"]\",tests/file_8_2.py,20,0,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,9,105,unknown,,2026-12-14T17:20:09.186000Z,\"[\"\"v1\"\"]\",src/file_9_1.py,50,0,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,10,105,unknown,,2026-12-14T17:25:43.125000Z,\"[\"\"v2\"\"]\",src/file_10_1.py,60,0,True,,True,\"{\"\"project_id\"\":null,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n"
  },
  "project": {
    "summary": {
      "total_changes": 600,
      "ai_changes": 190,
      "human_changes": 300,
      "unknown_changes": 110,
      "ai_percentage": 31.7,
      "human_percentage": 50.0,
      "unknown_percentage": 18.3,
      "total_mr": 8,
      "incomplete_files": 0,
      "incomplete_mr": 0
    },
    "agents": [
      {
        "author_id": 101,
        "name": "Agent A",
        "changes": 100,
        "share_of_total": 16.7,
        "total_mr": 1
      },
      {
        "author_id": 102,
        "name": "Agent B",
        "changes": 90,
        "share_of_total": 15.0,
        "total_mr": 2
      }
    ],
    "merge_requests": [
      {
        "project_id": 7,
        "mr_id": 1,
        "author_id": 101,
        "created_at": "2026-12-14T16:48:18.636000Z",
        "merged_at": "2026-12-14T16:49:13.065000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 100,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 3,
        "author_id": 102,
        "created_at": "2026-12-14T17:03:37.409000Z",
        "merged_at": "2026-12-14T17:19:37.771000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 50,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 4,
        "author_id": 103,
        "created_at": "2026-12-14T17:03:58.597000Z",
        "merged_at": "2026-12-14T17:18:08.218000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 200,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 5,
        "author_id": 102,
        "created_at": "2026-12-14T17:04:10.638000Z",
        "merged_at": "2026-12-14T17:25:32.442000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 40,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 7,
        "author_id": 103,
        "created_at": "2026-12-14T17:07:43.038000Z",
        "merged_at": "2026-12-14T17:26:15.156000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 20,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "author_id": 104,
        "created_at": "2026-12-14T17:10:11.844000Z",
        "merged_at": "2026-12-14T17:25:12.629000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 80,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 9,
        "author_id": 105,
        "created_at": "2026-12-14T17:14:42.831000Z",
        "merged_at": "2026-12-14T17:20:09.186000Z",
        "web_url": null,
        "category": "unknown",
        "label_source": null,
        "changes": 50,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 10,
        "author_id": 105,
        "created_at": "2026-12-14T17:15:36.735000Z",
        "merged_at": "2026-12-14T17:25:43.125000Z",
        "web_url": null,
        "category": "unknown",
        "label_source": null,
        "changes": 60,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      }
    ],
    "files": [
      {
        "project_id": 7,
        "mr_id": 1,
        "path": "src/api.py",
        "additions": 80,
        "deletions": 20,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 3,
        "path": "tests/test_api.py",
        "additions": 40,
        "deletions": 10,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 4,
        "path": "src/file_4_1.py",
        "additions": 170,
        "deletions": 30,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 5,
        "path": "src/file_5_1.py",
        "additions": 0,
        "deletions": 40,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 7,
        "path": "src/api.py",
        "additions": 20,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "path": "src/file_8_1.py",
        "additions": 60,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "path": "tests/file_8_2.py",
        "additions": 20,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 9,
        "path": "src/file_9_1.py",
        "additions": 50,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 10,
        "path": "src/file_10_1.py",
        "additions": 60,
        "deletions": 0,
        "complete": true
      }
    ],
    "csv": "dataset_id,contract_version,labels_version,metric_version,status,project_id,mr_id,author_id,category,label_source,merged_at,release_tags,path,additions,deletions,complete,web_url,mr_complete,filters\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,1,101,ai,training,2026-12-14T16:49:13.065000Z,\"[\"\"v1\"\"]\",src/api.py,80,20,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,3,102,ai,training,2026-12-14T17:19:37.771000Z,\"[\"\"v1\"\"]\",tests/test_api.py,40,10,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,4,103,human,training,2026-12-14T17:18:08.218000Z,\"[\"\"v1\"\"]\",src/file_4_1.py,170,30,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,5,102,ai,training,2026-12-14T17:25:32.442000Z,\"[\"\"v2\"\"]\",src/file_5_1.py,0,40,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,7,103,human,training,2026-12-14T17:26:15.156000Z,\"[\"\"v2\"\"]\",src/api.py,20,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,8,104,human,training,2026-12-14T17:25:12.629000Z,\"[\"\"v2\"\"]\",src/file_8_1.py,60,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,8,104,human,training,2026-12-14T17:25:12.629000Z,\"[\"\"v2\"\"]\",tests/file_8_2.py,20,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,9,105,unknown,,2026-12-14T17:20:09.186000Z,\"[\"\"v1\"\"]\",src/file_9_1.py,50,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,10,105,unknown,,2026-12-14T17:25:43.125000Z,\"[\"\"v2\"\"]\",src/file_10_1.py,60,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":null,\"\"start\"\":null,\"\"end\"\":null}\"\r\n"
  },
  "v1": {
    "summary": {
      "total_changes": 400,
      "ai_changes": 150,
      "human_changes": 200,
      "unknown_changes": 50,
      "ai_percentage": 37.5,
      "human_percentage": 50.0,
      "unknown_percentage": 12.5,
      "total_mr": 4,
      "incomplete_files": 0,
      "incomplete_mr": 0
    },
    "agents": [
      {
        "author_id": 101,
        "name": "Agent A",
        "changes": 100,
        "share_of_total": 25.0,
        "total_mr": 1
      },
      {
        "author_id": 102,
        "name": "Agent B",
        "changes": 50,
        "share_of_total": 12.5,
        "total_mr": 1
      }
    ],
    "merge_requests": [
      {
        "project_id": 7,
        "mr_id": 1,
        "author_id": 101,
        "created_at": "2026-12-14T16:48:18.636000Z",
        "merged_at": "2026-12-14T16:49:13.065000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 100,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 3,
        "author_id": 102,
        "created_at": "2026-12-14T17:03:37.409000Z",
        "merged_at": "2026-12-14T17:19:37.771000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 50,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 4,
        "author_id": 103,
        "created_at": "2026-12-14T17:03:58.597000Z",
        "merged_at": "2026-12-14T17:18:08.218000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 200,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 9,
        "author_id": 105,
        "created_at": "2026-12-14T17:14:42.831000Z",
        "merged_at": "2026-12-14T17:20:09.186000Z",
        "web_url": null,
        "category": "unknown",
        "label_source": null,
        "changes": 50,
        "complete": true,
        "release_tags": [
          "v1"
        ]
      }
    ],
    "files": [
      {
        "project_id": 7,
        "mr_id": 1,
        "path": "src/api.py",
        "additions": 80,
        "deletions": 20,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 3,
        "path": "tests/test_api.py",
        "additions": 40,
        "deletions": 10,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 4,
        "path": "src/file_4_1.py",
        "additions": 170,
        "deletions": 30,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 9,
        "path": "src/file_9_1.py",
        "additions": 50,
        "deletions": 0,
        "complete": true
      }
    ],
    "csv": "dataset_id,contract_version,labels_version,metric_version,status,project_id,mr_id,author_id,category,label_source,merged_at,release_tags,path,additions,deletions,complete,web_url,mr_complete,filters\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,1,101,ai,training,2026-12-14T16:49:13.065000Z,\"[\"\"v1\"\"]\",src/api.py,80,20,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v1\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,3,102,ai,training,2026-12-14T17:19:37.771000Z,\"[\"\"v1\"\"]\",tests/test_api.py,40,10,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v1\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,4,103,human,training,2026-12-14T17:18:08.218000Z,\"[\"\"v1\"\"]\",src/file_4_1.py,170,30,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v1\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,9,105,unknown,,2026-12-14T17:20:09.186000Z,\"[\"\"v1\"\"]\",src/file_9_1.py,50,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v1\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n"
  },
  "v2": {
    "summary": {
      "total_changes": 200,
      "ai_changes": 40,
      "human_changes": 100,
      "unknown_changes": 60,
      "ai_percentage": 20.0,
      "human_percentage": 50.0,
      "unknown_percentage": 30.0,
      "total_mr": 4,
      "incomplete_files": 0,
      "incomplete_mr": 0
    },
    "agents": [
      {
        "author_id": 102,
        "name": "Agent B",
        "changes": 40,
        "share_of_total": 20.0,
        "total_mr": 1
      }
    ],
    "merge_requests": [
      {
        "project_id": 7,
        "mr_id": 5,
        "author_id": 102,
        "created_at": "2026-12-14T17:04:10.638000Z",
        "merged_at": "2026-12-14T17:25:32.442000Z",
        "web_url": null,
        "category": "ai",
        "label_source": "training",
        "changes": 40,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 7,
        "author_id": 103,
        "created_at": "2026-12-14T17:07:43.038000Z",
        "merged_at": "2026-12-14T17:26:15.156000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 20,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "author_id": 104,
        "created_at": "2026-12-14T17:10:11.844000Z",
        "merged_at": "2026-12-14T17:25:12.629000Z",
        "web_url": null,
        "category": "human",
        "label_source": "training",
        "changes": 80,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      },
      {
        "project_id": 7,
        "mr_id": 10,
        "author_id": 105,
        "created_at": "2026-12-14T17:15:36.735000Z",
        "merged_at": "2026-12-14T17:25:43.125000Z",
        "web_url": null,
        "category": "unknown",
        "label_source": null,
        "changes": 60,
        "complete": true,
        "release_tags": [
          "v2"
        ]
      }
    ],
    "files": [
      {
        "project_id": 7,
        "mr_id": 5,
        "path": "src/file_5_1.py",
        "additions": 0,
        "deletions": 40,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 7,
        "path": "src/api.py",
        "additions": 20,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "path": "src/file_8_1.py",
        "additions": 60,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 8,
        "path": "tests/file_8_2.py",
        "additions": 20,
        "deletions": 0,
        "complete": true
      },
      {
        "project_id": 7,
        "mr_id": 10,
        "path": "src/file_10_1.py",
        "additions": 60,
        "deletions": 0,
        "complete": true
      }
    ],
    "csv": "dataset_id,contract_version,labels_version,metric_version,status,project_id,mr_id,author_id,category,label_source,merged_at,release_tags,path,additions,deletions,complete,web_url,mr_complete,filters\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,5,102,ai,training,2026-12-14T17:25:32.442000Z,\"[\"\"v2\"\"]\",src/file_5_1.py,0,40,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v2\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,7,103,human,training,2026-12-14T17:26:15.156000Z,\"[\"\"v2\"\"]\",src/api.py,20,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v2\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,8,104,human,training,2026-12-14T17:25:12.629000Z,\"[\"\"v2\"\"]\",src/file_8_1.py,60,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v2\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,8,104,human,training,2026-12-14T17:25:12.629000Z,\"[\"\"v2\"\"]\",tests/file_8_2.py,20,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v2\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n025faf97a61cc116add401cfdf94254501769471b823dc8ea9cba67fd1ad64a9,2.0,training,1.0,ok,7,10,105,unknown,,2026-12-14T17:25:43.125000Z,\"[\"\"v2\"\"]\",src/file_10_1.py,60,0,True,,True,\"{\"\"project_id\"\":7,\"\"group_id\"\":null,\"\"release_tag\"\":\"\"v2\"\",\"\"start\"\":null,\"\"end\"\":null}\"\r\n"
  },
  "empty": {
    "summary": {
      "total_changes": 0,
      "ai_changes": 0,
      "human_changes": 0,
      "unknown_changes": 0,
      "ai_percentage": null,
      "human_percentage": null,
      "unknown_percentage": null,
      "total_mr": 0,
      "incomplete_files": 0,
      "incomplete_mr": 0
    },
    "agents": [],
    "merge_requests": [],
    "files": [],
    "csv": "dataset_id,contract_version,labels_version,metric_version,status,project_id,mr_id,author_id,category,label_source,merged_at,release_tags,path,additions,deletions,complete,web_url,mr_complete,filters\r\n"
  }
};

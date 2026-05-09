/**
 * 视频分发助手 - 抖音平台实现
 * 
 * 支持功能：
 * 1. 获取账号信息
 * 2. 获取作品列表
 * 3. 填写表单
 * 4. 自动发布
 */
// import type { FileData, SyncData, VideoData } from "../common";

// export async function VideoDouyin(data: SyncData) {
//   console.log("[抖音视频] 开始执行视频上传流程");
//   console.log("[抖音视频] 当前页面URL:", window.location.href);
  

//   async function uploadVideo(file: File): Promise<void> {
//     console.log("[抖音视频] 开始上传视频文件:", file.name);
    
//     // 尝试多种选择器找到文件输入框
//     const selectors = [
//       'input[type="file"]',
//       'input[accept*="video"]',
//       'input[accept*=".mp4"]',
//     ];
    
//     let fileInput: HTMLInputElement | null = null;
    
//     for (const selector of selectors) {
//       try {
//         fileInput = (await waitForElement(selector)) as HTMLInputElement;
//         if (fileInput) {
//           console.log(`[抖音视频] 找到文件输入框: ${selector}`);
//           break;
//         }
//       } catch (e) {
//         console.log(`[抖音视频] 选择器 ${selector} 未找到元素，尝试下一个`);
//       }
//     }
    
//     if (!fileInput) {
//       throw new Error("[抖音视频] 未找到文件上传输入框");
//     }

//     // 创建一个新的 File 对象，因为某些浏览器可能不允许直接设置 fileInput.files
//     const dataTransfer = new DataTransfer();
//     dataTransfer.items.add(file);
//     fileInput.files = dataTransfer.files;

//     // 触发 change 事件
//     const changeEvent = new Event("change", { bubbles: true });
//     fileInput.dispatchEvent(changeEvent);

//     // 触发 input 事件
//     const inputEvent = new Event("input", { bubbles: true });
//     fileInput.dispatchEvent(inputEvent);

//     console.log("[抖音视频] 视频上传事件已触发");
//   }

//   async function uploadCover(cover: FileData): Promise<void> {
//     console.log("尝试上传封面", cover);
//     const coverUploadContainer = await waitForElement("div.content-upload-new");
//     console.log("封面上传容器", coverUploadContainer);
//     if (!coverUploadContainer) return;

//     const coverUploadButton = coverUploadContainer.firstChild?.firstChild?.firstChild as HTMLElement;
//     console.log("封面上传按钮", coverUploadButton);
//     if (!coverUploadButton) return;

//     coverUploadButton.click();
//     await new Promise((resolve) => setTimeout(resolve, 1000));

//     const fileInput = (await waitForElement('input[type="file"].semi-upload-hidden-input')) as HTMLInputElement;
//     console.log("封面文件输入框", fileInput);
//     if (!fileInput) return;

//     if (!cover.type?.includes("image/")) {
//       console.log("提供的封面文件不是图片类型", cover);
//       return;
//     }

//     const response = await fetch(cover.url);
//     const arrayBuffer = await response.arrayBuffer();
//     const imageFile = new File([arrayBuffer], cover.name, { type: cover.type });

//     const dataTransfer = new DataTransfer();
//     dataTransfer.items.add(imageFile);
//     fileInput.files = dataTransfer.files;

//     const changeEvent = new Event("change", { bubbles: true });
//     fileInput.dispatchEvent(changeEvent);

//     const inputEvent = new Event("input", { bubbles: true });
//     fileInput.dispatchEvent(inputEvent);

//     console.log("封面文件上传操作已触发");
//     await new Promise((resolve) => setTimeout(resolve, 3000));

//     const doneButtons = document.querySelectorAll("button.semi-button.semi-button-primary.semi-button-light");
//     console.log("完成按钮列表", doneButtons);
//     const doneButton = Array.from(doneButtons).find((button) => button.textContent === "完成");
//     console.log("完成按钮", doneButton);
//     if (doneButton) {
//       (doneButton as HTMLElement).click();
//     }
//   }

//   try {
//     const { content, video, title, tags, cover, scheduledPublishTime } = data.data as VideoData;
    
//     console.log("[抖音视频] 准备开始上传流程");
//     console.log("[抖音视频] 视频信息:", { title, hasVideo: !!video, hasCover: !!cover });
    
//     // 等待页面完全加载 - 抖音创作者页面使用动态加载
//     console.log("[抖音视频] 等待页面加载完成...");
//     await new Promise((resolve) => setTimeout(resolve, 3000));
    
//     // 处理视频上传
//     if (video) {
//       console.log("[抖音视频] 开始下载视频文件:", video.url);
//       const response = await fetch(video.url);
//       const blob = await response.blob();
//       const videoFile = new File([blob], video.name, { type: video.type });
//       console.log(`[抖音视频] 视频文件准备完成: ${videoFile.name} ${videoFile.type} ${videoFile.size}`);

//       await uploadVideo(videoFile);
//       console.log("[抖音视频] 视频上传已初始化，等待上传进度...");
      
//       // 等待视频上传开始，页面会有变化
//       await new Promise((resolve) => setTimeout(resolve, 5000));
//     } else {
//       console.log("[抖音视频] 没有视频文件，跳过上传");
//     }

//     // 等待上传界面稳定
//     await new Promise((resolve) => setTimeout(resolve, 2000));

//     // 处理标题输入 - 尝试多种选择器
//     console.log("[抖音视频] 开始填写标题");
//     const titleSelectors = [
//       'input[placeholder*="作品标题"]',
//       'input[placeholder*="标题"]',
//       'input[placeholder*="填写标题"]',
//       'input[class*="title"]',
//     ];
    
//     let titleInput: HTMLInputElement | null = null;
//     for (const selector of titleSelectors) {
//       try {
//         titleInput = (await waitForElement(selector)) as HTMLInputElement;
//         if (titleInput) {
//           console.log(`[抖音视频] 找到标题输入框: ${selector}`);
//           break;
//         }
//       } catch (e) {
//         console.log(`[抖音视频] 标题选择器 ${selector} 未找到`);
//       }
//     }
    
//     if (titleInput) {
//       titleInput.value = title || content.slice(0, 20);
//       titleInput.dispatchEvent(new Event("input", { bubbles: true }));
//       console.log("[抖音视频] 标题已填写:", titleInput.value);
//     } else {
//       console.log("[抖音视频] 未找到标题输入框");
//     }

//     // 填写内容和标签
//     console.log("[抖音视频] 开始填写内容");
//     const contentSelectors = [
//       'div.zone-container.editor-kit-container.editor.editor-comp-publish[contenteditable="true"]',
//       'div[contenteditable="true"]',
//       'div.editor-kit-container[contenteditable="true"]',
//     ];
    
//     let contentEditor: HTMLDivElement | null = null;
//     for (const selector of contentSelectors) {
//       try {
//         contentEditor = (await waitForElement(selector)) as HTMLDivElement;
//         if (contentEditor) {
//           console.log(`[抖音视频] 找到内容编辑器: ${selector}`);
//           break;
//         }
//       } catch (e) {
//         console.log(`[抖音视频] 内容编辑器选择器 ${selector} 未找到`);
//       }
//     }
    
//     if (contentEditor) {
//       // 填写描述内容
//       contentEditor.focus();
//       const contentPasteEvent = new ClipboardEvent("paste", {
//         bubbles: true,
//         cancelable: true,
//         clipboardData: new DataTransfer(),
//       });

//       contentPasteEvent.clipboardData.setData("text/plain", `${content} `);
//       contentEditor.dispatchEvent(contentPasteEvent);
//       console.log("[抖音视频] 内容已填写");

//       // 处理标签
//       if (tags && tags.length > 0) {
//         const tagsToSync = tags.slice(0, 5);
//         for (const tag of tagsToSync) {
//           console.log("[抖音视频] 添加标签:", tag);
//           contentEditor.focus();

//           const pasteEvent = new ClipboardEvent("paste", {
//             bubbles: true,
//             cancelable: true,
//             clipboardData: new DataTransfer(),
//           });

//           pasteEvent.clipboardData.setData("text/plain", ` #${tag}`);
//           contentEditor.dispatchEvent(pasteEvent);

//           await new Promise((resolve) => setTimeout(resolve, 1000));
//         }
//       }
//     } else {
//       console.log("[抖音视频] 未找到内容编辑器");
//     }

//     // 处理封面上传
//     if (cover) {
//       console.log("[抖音视频] 开始上传封面");
//       await new Promise((resolve) => setTimeout(resolve, 2000));
//       await uploadCover(cover);
//     }

//     // 处理定时发布
//     if (scheduledPublishTime) {
//       console.log("[抖音视频] 设置定时发布");
//       await new Promise((resolve) => setTimeout(resolve, 2000));
//       const labels = document.querySelectorAll("label");
//       console.log("[抖音视频] labels -->", labels);
//       const scheduledLabel = Array.from(labels).find((label) => label.textContent?.includes("定时发布"));
//       console.log("[抖音视频] scheduledLabel -->", scheduledLabel);
//       if (scheduledLabel) {
//         (scheduledLabel as HTMLElement).click();
//         await new Promise((resolve) => setTimeout(resolve, 500));

//         const publishTimeInput = document.querySelector('input[format="yyyy-MM-dd HH:mm"]') as HTMLInputElement;
//         console.log("[抖音视频] publishTimeInput -->", publishTimeInput);
//         if (publishTimeInput) {
//           publishTimeInput.value = formatDate(new Date(scheduledPublishTime));
//           publishTimeInput.dispatchEvent(new Event("input", { bubbles: true }));
//           publishTimeInput.dispatchEvent(new Event("change", { bubbles: true }));
//           console.log("[抖音视频] 定时发布时间已设置:", publishTimeInput.value);
//         }
//       }
//       await new Promise((resolve) => setTimeout(resolve, 3000));
//       // 处理自动发布
//       const buttons = document.querySelectorAll("button");
//       const publishButton = Array.from(buttons).find((button) => button.textContent === "发布");

//       if (publishButton) {
//         console.log("[抖音视频] 点击发布按钮");
//         publishButton.click();
//       } else {
//         console.log('[抖音视频] 未找到"发布"按钮');
//       }
//     }
    
//     console.log("[抖音视频] 上传流程完成");
//   } catch (error) {
//     console.error("[抖音视频] 发布过程中出错:", error);
//   }
// }




class DouyinPlatform extends PlatformBase {
  constructor() {
    super('抖音');
    this.platform = 'douyin';
    
    // 页面 URL 模式
    this.pagePatterns = {
      home: /creator\.douyin\.com\/creator-micro\/home/,
      upload: /creator\.douyin\.com\/creator-micro\/content\/upload/,
      publish: /creator\.douyin\.com\/creator-micro\/content\/publish/,
      works: /creator\.douyin\.com\/creator-micro\/post/,
    };
    
    // API 配置
    this.apiBase = 'https://creator.douyin.com';
  }

  /**
   * 获取页面 URL 模式
   */
  getPagePattern() {
    // 匹配所有抖音创作者中心页面
    return /creator\.douyin\.com/;
  }

  /**
   * 获取当前页面类型
   */
  getCurrentPageType() {
    const url = window.location.href;
    for (const [type, pattern] of Object.entries(this.pagePatterns)) {
      if (pattern.test(url)) {
        return type;
      }
    }
    return 'unknown';
  }

  /**
   * 获取账号信息
   * 请求: https://creator.douyin.com/aweme/v1/creator/user/info/
   */
  async getAccountInfo() {
    console.log('[抖音] 开始获取账号信息...');
    
    try {
      // 方法1: 直接调用 API
      const data = await this.fetchAccountInfo();
      if (data) {
        return this.parseAccountInfo(data);
      }
    } catch (e) {
      console.error('[抖音] API 获取失败:', e);
    }        
  }

  /**
   * 通过 API 获取账号信息
   */
  async fetchAccountInfo() {
    const url = `${this.apiBase}/aweme/v1/creator/user/info/`;
    
    // 需要同源请求，获取当前页面的 cookie
    const response = await fetch(url, {
      method: 'GET',
      credentials: 'include', // 携带 cookie
      headers: {
        'Accept': 'application/json',
        'Referer': window.location.href,
      }
    });
    
    if (response.ok) {
      return await response.json();
    }else{
      console.error('[抖音] API 请求失败:', response.status);
    }
  
    return null;
  }

  /**
   * 解析账号信息
   */
  parseAccountInfo(data) {
    if (!data) return null;
    
    // 根据抖音 API 响应格式解析
    const profile = data.user_profile;
    
    return {
      platform: 'douyin',
      account_name: profile.nick_name,
      avatar_url: profile.avatar_url,
      account_id: profile.secret_id,
      fans_count: profile.follower_count,
      follow_count: profile.following_count,
      like_count: profile.total_favorited,
      video_count: profile.video_count,
      description: profile.signature,
      raw_data: data,
    };
  }
  /**
   * 获取作品列表
   */
  async getWorksList() {
    console.log('[抖音] 开始获取作品列表...');
    
    try {
      // 方法1: 从页面 API 获取
      const data = await this.fetchWorksList();
      if (data && data.aweme_list) {
        return this.parseWorksList(data.aweme_list);
      }
    } catch (e) {
      console.error('[抖音] API 获取失败:', e);
    }
        
    return [];
  }

  /**
   * 获取作品列表 API
   */
  async fetchWorksList() {
    console.log('[抖音] 开始获取作品列表...');
    
    const allWorks = [];
    let maxCursor = 0;
    let hasMore = true;
    let pageCount = 0;
    const maxPages = 100; // 最多翻100页，防止无限循环
    
    try {
      while (hasMore && pageCount < maxPages) {
        pageCount++;
        console.log(`[抖音] 获取第 ${pageCount} 页数据...`);
        
        const data = await this.fetchWorksPage(maxCursor);
        
        if (!data || data.status_code !== 0) {
          console.error('[抖音] API 返回错误:', data);
          break;
        }
        
        // 添加当前页的作品
        if (data.aweme_list && data.aweme_list.length > 0) {
          allWorks.push(...data.aweme_list);
          console.log(`[抖音] 第 ${pageCount} 页获取到 ${data.aweme_list.length} 个作品`);
        }
        
        // 检查是否还有更多数据
        hasMore = data.has_more;
        maxCursor = data.max_cursor;
        
        // 如果没有更多数据，退出循环
        if (!hasMore) {
          console.log('[抖音] 所有数据获取完成');
          break;
        }
        
        // 短暂延迟，避免请求过快
        await new Promise(resolve => setTimeout(resolve, 500));
      }
      
      console.log(`[抖音] 共获取 ${allWorks.length} 个作品，翻页 ${pageCount} 次`);
      
      return {
        aweme_list: allWorks,
        total: allWorks.length,
        pages: pageCount,
        has_more: false,
        max_cursor: maxCursor,
        min_cursor: 0,
        status_code: 0,
        status_msg: 'success'
      };
      
    } catch (error) {
      console.error('[抖音] 获取作品列表失败:', error);
      return null;
    }
  }
  
  /**
   * 获取单页作品数据
   */
  async fetchWorksPage(maxCursor = 0) {
    const url = new URL('https://creator.douyin.com/janus/douyin/creator/pc/work_list');
    
    // 构建查询参数
    const params = {
      scene: 'star_atlas',
      device_platform: 'android',
      status: 0,
      count: 12,
      max_cursor: maxCursor,
      cookie_enabled: true,
      screen_width: window.screen.width,
      screen_height: window.screen.height,
      browser_language: navigator.language,
      browser_platform: navigator.platform,
      browser_name: 'Mozilla',
      browser_version: encodeURIComponent(navigator.userAgent),
      browser_online: navigator.onLine,
      timezone_name: Intl.DateTimeFormat().resolvedOptions().timeZone,
      aid: 1128,
      support_h265: 1
    };
    
    // 添加查询参数
    Object.keys(params).forEach(key => {
      url.searchParams.append(key, params[key]);
    });
    
    try {
      console.log('[抖音] 请求URL:', url.toString());
      
      const response = await fetch(url.toString(), {
        method: 'GET',
        credentials: 'include', // 携带cookie
        headers: {
          'Accept': 'application/json, text/plain, */*',
          'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
          'Cache-Control': 'no-cache',
          'Pragma': 'no-cache',
          'Sec-Ch-Ua': '"Not)A;Brand";v="99", "Google Chrome";v="127", "Chromium";v="127"',
          'Sec-Ch-Ua-Mobile': '?0',
          'Sec-Ch-Ua-Platform': '"macOS"',
          'Sec-Fetch-Dest': 'empty',
          'Sec-Fetch-Mode': 'cors',
          'Sec-Fetch-Site': 'same-origin',
          'Referer': 'https://creator.douyin.com/creator-micro/home',
          'User-Agent': navigator.userAgent
        }
      });
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      
      const text = await response.text();
      console.log('[抖音] 响应长度:', text.length);
      
      // 尝试解析JSON
      const data = JSON.parse(text);
      
      // 验证响应格式
      if (typeof data !== 'object' || data === null) {
        throw new Error('响应不是有效的JSON对象');
      }
      
      return data;
      
    } catch (error) {
      console.error('[抖音] 单页请求失败:', error);
      throw error;
    }
  }

  /**
   * 解析作品列表
   */
  parseWorksList(awemeList) {
    if (!Array.isArray(awemeList)) {
      console.warn('[抖音] awemeList 不是数组:', awemeList);
      return [];
    }

    return awemeList.map(item => ({
      platform: 'douyin',
      item_id:item.aweme_id,
      cover_url:item.Cover?.url_list[0],
      h_cover_url:item.horizontal_cover?.url_list[0],
      account_id:item.author.sec_uid,
      title:item.item_title,
      description:item.desc,
      caption:item.caption,
      audio_url:item.music?.play_url?.uri,
      share_url:item.share_url,
      download_url:item.video?.download_addr?.url_list[0],
      duration:item.video?.duration/1000,
      favorite_count:item.statistics?.collect_count,
      comment_count:item.statistics?.comment_count,
      like_count:item.statistics?.digg_count,
      play_count:item.statistics?.play_count,
      share_count:item.statistics?.share_count,
      publish_time:item.create_time,
      status:item.status.is_private ? 'private' : 'public',
      raw_data:item
    }));
  }

  /**
   * 填写表单
   */
  async fillForm(task) {
    console.log('[抖音] 开始填写表单...', task);
    // 填写标题
    if (task.title) {
      await this.fillTitle(task.title);
    }
    
    // 填写描述
    if (task.description) {
      await this.fillDescription(task.description);
    }
    
    // 填写标签
    if (task.tags && task.tags.length) {
      await this.fillTags(task.tags);
    }
    
    console.log('[抖音] 表单填写完成');
    return true;
  }

  /**
   * 填写标题
   */
  async fillTitle(title) {
    const selectors = [
      'input[placeholder*="标题"]',
      'input[placeholder*="填写标题"]',
      'input[placeholder*="添加标题"]',
      '[class*="title"] input',
      'input[maxlength="30"]',
      '.semi-input',
      'textarea[placeholder*="标题"]',
    ];
    
    for (const selector of selectors) {
      try {
        const element = await this.waitForElement(selector, 3000);
        this.simulateInput(element, title);
        console.log('[抖音] 标题已填写:', title);
        return true;
      } catch (e) {
        continue;
      }
    }
    
    console.warn('[抖音] 未找到标题输入框');
    return false;
  }

  /**
   * 填写描述
   */
  async fillDescription(description) {
    const selectors = [
      'textarea[placeholder*="描述"]',
      'textarea[placeholder*="简介"]',
      'textarea[placeholder*="添加描述"]',
      '[class*="desc"] textarea',
      '[class*="content"] textarea',
      '.semi-textarea',
    ];
    
    for (const selector of selectors) {
      try {
        const element = await this.waitForElement(selector, 3000);
        this.simulateInput(element, description);
        console.log('[抖音] 描述已填写');
        return true;
      } catch (e) {
        continue;
      }
    }
    
    console.warn('[抖音] 未找到描述输入框');
    return false;
  }

  /**
   * 填写标签
   */
  async fillTags(tags) {
    const selectors = [
      'input[placeholder*="话题"]',
      'input[placeholder*="标签"]',
      'input[placeholder*="添加话题"]',
      '[class*="tag"] input',
    ];
    
    for (const selector of selectors) {
      try {
        const input = await this.waitForElement(selector, 3000);
        
        for (const tag of tags) {
          this.simulateInput(input, `#${tag}`);
          await new Promise(r => setTimeout(r, 300));
          
          // 按回车确认
          input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
          await new Promise(r => setTimeout(r, 200));
        }
        
        console.log('[抖音] 标签已填写:', tags);
        return true;
      } catch (e) {
        continue;
      }
    }
    
    console.warn('[抖音] 未找到标签输入框');
    return false;
  }

  /**
   * 自动发布
   */
  async autoPublish(task) {
    console.log('[抖音] 开始自动发布...');
    
    const pageType = this.getCurrentPageType();
    
    if (pageType !== 'upload' && pageType !== 'publish') {
      throw new Error('请在视频上传页面进行发布');
    }
    
    // 等待视频上传完成
    await this.waitForVideoUpload(task);
    await this.fillForm(task);
    
    // 查找发布按钮
    // const publishBtn = await this.findPublishButton();
    // if (publishBtn) {
    //   publishBtn.click();
    //   console.log('[抖音] 已点击发布按钮');
    //   return true;
    // }
    
    // throw new Error('未找到发布按钮');
  }
  async uploadVideo(file) {
    console.log("[抖音视频] 开始上传视频文件:", file.name);
    
    // 尝试多种选择器找到文件输入框
    const selectors = [
      'input[type="file"]',
      'input[accept*="video"]',
      'input[accept*=".mp4"]',
    ];
    
    let fileInput = null;
    
    for (const selector of selectors) {
      try {
        fileInput = await this.waitForElement(selector);
        if (fileInput) {
          console.log(`[抖音视频] 找到文件输入框: ${selector}`);
          break;
        }
      } catch (e) {
        console.log(`[抖音视频] 选择器 ${selector} 未找到元素，尝试下一个`);
      }
    }
    
    if (!fileInput) {
      throw new Error("[抖音视频] 未找到文件上传输入框");
    }

    // 创建一个新的 File 对象，因为某些浏览器可能不允许直接设置 fileInput.files
    const dataTransfer = new DataTransfer();
    dataTransfer.items.add(file);
    fileInput.files = dataTransfer.files;

    // 触发 change 事件
    const changeEvent = new Event("change", { bubbles: true });
    fileInput.dispatchEvent(changeEvent);

    // 触发 input 事件
    const inputEvent = new Event("input", { bubbles: true });
    fileInput.dispatchEvent(inputEvent);

    console.log("[抖音视频] 视频上传事件已触发");
  }
  /**
   * 等待视频上传完成
   */
  async waitForVideoUpload(task) {
    console.log('[抖音] 等待视频上传...');
    var media = task.media
    console.log(media)
        // 处理视频上传
    if (media.file_url) {
      console.log("[抖音视频] 开始下载视频文件:", media.file_url);
      const response = await fetch(media.file_url);
      const blob = await response.blob();
      const videoFile = new File([blob], media.file_name, { type: media.mime_type });
      console.log(`[抖音视频] 视频文件准备完成: ${videoFile.name} ${videoFile.type} ${videoFile.size}`);

      await this.uploadVideo(videoFile);
      console.log("[抖音视频] 视频上传已初始化，等待上传进度...");
      
      // 等待视频上传开始，页面会有变化
      await new Promise((resolve) => setTimeout(resolve, 5000));
    } else {
      console.log("[抖音视频] 没有视频文件，跳过上传");
    }

    
    // 检查上传进度
    const progressSelectors = [
      '[class*="progress"]',
      '[class*="upload"]',
      '[class*="processing"]',
    ];
    
    let attempts = 0;
    const maxAttempts = 60; // 最多等待 60 秒
    
    while (attempts < maxAttempts) {
      // 检查是否有上传进度或处理中标识
      let isUploading = false;
      for (const selector of progressSelectors) {
        const el = document.querySelector(selector);
        if (el && el.offsetParent !== null) {
          const text = el.textContent.toLowerCase();
          if (text.includes('上传') || text.includes('处理') || text.includes('progress')) {
            isUploading = true;
            break;
          }
        }
      }
      
      if (!isUploading) {
        // 检查是否上传成功（显示视频预览）
        const preview = document.querySelector('[class*="preview"], [class*="video-preview"], video');
        if (preview) {
          console.log('[抖音] 视频上传完成');
          return true;
        }
      }
      
      await new Promise(r => setTimeout(r, 1000));
      attempts++;
    }
    
    throw new Error('视频上传超时');
  }

  // /**
  //  * 查找发布按钮
  //  */
  // async findPublishButton() {
  //   const selectors = [
  //     'button:has-text("发布")',
  //     'button:has-text("立即发布")',
  //     'button:has-text("发布作品")',
  //     '[class*="publish"] button',
  //     '[class*="submit"] button',
  //     '.semi-button:has-text("发布")',
  //   ];
    
  //   // 文本匹配选择器不直接支持，改为遍历
  //   const buttons = document.querySelectorAll('button, [class*="button"]');
    
  //   for (const btn of buttons) {
  //     const text = btn.textContent.trim();
  //     if (text.includes('发布') && !text.includes('定时')) {
  //       return btn;
  //     }
  //   }
    
  //   return null;
  // }
}

// 注册平台
const douyinPlatform = new DouyinPlatform();
PlatformManager.register(douyinPlatform);



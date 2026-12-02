(function(){
  var LANG_BCP = {
    en: "en-IN",
    bn: "bn-IN",
    hi: "hi-IN",
    mr: "mr-IN",
    kn: "kn-IN"
  };

  var LANG_VOICE_HINTS = {
    en: ["english", "en-in", "en_in", "india"],
    bn: ["bengali", "bangla", "বাংলা", "bn-in", "bn_in"],
    hi: ["hindi", "हिन्दी", "हिंदी", "hi-in", "hi_in"],
    mr: ["marathi", "मराठी", "mr-in", "mr_in"],
    kn: ["kannada", "ಕನ್ನಡ", "kn-in", "kn_in"]
  };

  var LANG_TEXT = {
    en: {
      nDash:"Dashboard", nDiag:"Diagnose", nAi:"AI Mentor", nComm:"Community", nSch:"Schemes", nPr:"Prices", nUse:"How to use",
      nRes:"Resources", nHist:"History", nProf:"Profile",
      btnLogin:"Login", btnReg:"Register", btnAdminLogin:"🛡️ Admin Login", btnLogout:"Logout",
      mProf:"My profile", mDetect:"🔬 Detect disease", mPreds:"📋 My predictions", mFeed:"💬 Feedback & support",
      mLogin:"🔐 Farmer login", mReg:"📝 Farmer register", mRes:"📚 Agricultural resources",
      mSet:"Settings", mThm:"Switch theme", mAbt:"About", mAdmin:"🛡️ Admin Portal", mSignOut:"🚪 Sign out",
      ft:"CropSathi AI · Farmer Crop Disease Detection & Advisory Platform",
      setTitle:"Settings", setLang:"Language", setThresh:"Confidence threshold:", setClose:"Close",
      abtTitle:"CropSathi AI", abtDesc:"CropSathi AI connects farmers with leaf disease diagnostics, multilingual crop advisory, community groups, government schemes, and Agmarknet/e-NAM market resources.",
      vY:"Verified", fid:"Farmer ID", dEd:"Edit", dDet:"🔬 Detect Disease", dPreds:"📋 My Predictions", dOut:"🚪 Logout",
      dSet:"Set up your farmer profile",
      dSub:"Register for an approved Farmer ID to save leaf diagnoses, join village chat, and post market listings.",
      dCr:"Register", dSign:"Sign in",
      h1a:"Photograph the leaf.", h1b:"Know the disease.",
      hsub:"Free crop disease help in Bengali, Hindi, Marathi, Kannada and English. Works cleanly on desktop and mobile.",
      cta:"Start diagnosis", regFarmer:"Register as Farmer",
      dtT:"Diagnose a leaf", dtS:"Choose the crop, add a photo, press Analyze.",
      engReady:"Engine: Inception CNN (server)", engUnavail:"Prediction service unavailable",
      dh:"Tap to take or upload a leaf photo", go:"Analyze", fullDiag:"Full diagnosis page", signSave:"Sign in to save predictions",
      res:"Results appear here.", btnListen:"🔊 Listen",
      aiT:"AI Mentor", aiS:"Ask about disease, fertiliser, schemes or prices.", aiOn:"Crop mentor · always available",
      mHi:"Namaste! I am your crop mentor. Tell me what you see on the plant.",
      sc1:"Leaves are turning yellow", sc2:"Brown spots on leaves", sc3:"Insects eating the leaves", sc4:"Plant is wilting", c2:"Which scheme can help me?",
      ask:"Type your question", aiAutoVoice:"🔊 Auto voice", aiListening:"Listening...",
      cT:"Community", cS:"Chat with farmers near you. Add a farmer using their Farmer ID.",
      cSignReq:"Sign in required", cLoading:"Loading chats...",
      cAdd:"Add by Farmer ID (CS-XXXXXX)", cJn:"Sign in with an approved farmer account to join community chat.",
      cJnFull:"Sign in with an approved farmer account to join village & nearby farmer chat.",
      cMs:"Type a message", cStore:"Data is saved in:", cVGroup:"Village Group", cChats:"Chats", cNearby:"Nearby approved farmers", cNoMsgs:"No messages yet. Say hello!", cYourDist:"Your district",
      sT:"Government schemes", sS:"Help for crop loss, income and natural farming. Press Open portal to register or get updates.",
      opn:"Open portal", sN:"Rules and amounts can change. Confirm on the official portal or at your KVK.",
      "sch_PM-KISAN":"₹6,000 a year in 3 instalments of ₹2,000 directly to eligible farmer bank accounts.",
      "sch_PMFBY":"Covers crop loss from pests, disease, and weather. Report loss within 72 hours on 14447.",
      "sch_Kisan Credit Card":"Low-interest short-term crop credit through your bank or PACS.",
      "sch_Soil Health Card":"Free soil testing to understand exact nutrient needs before applying fertilisers.",
      "sch_Natural Farming Mission":"Support for natural farming clusters and bio-input adoption. Ask your block agriculture office.",
      "sch_e-NAM":"Sell produce transparently online to linked agricultural mandis across India.",
      "sch_Farmers Portal":"Official portal for schemes and advisories. Kisan Call Centre: 1800-180-1551 (toll-free).",
      mkT:"Prices & Market", mkS:"Buy and sell crops, seed and bio fertiliser directly with farmers.",
      t1:"Browse deals", t2:"Post a listing",
      catAll:"All", catCrop:"🌾 Crop", catSeed:"🌱 Seed", catBio:"♻️ Bio fertiliser", catChem:"🧪 Chemical fertiliser", catOther:"📦 Other",
      mAvg:"Average asking price", mAvgEmpty:"No listings yet. Approved farmers can post the first deal.",
      mEco:"Prefer bio fertiliser, compost and neem products. They protect soil and water.",
      mOff:"Official mandi rates:", postItemPh:"Item (for example Potato)", postQtyPh:"Quantity", postPricePh:"Price per unit (₹)", postBtn:"Post listing", postSign:"Please sign in as an approved farmer to post deals.",
      uT:"How to use", uS:"Six simple steps.",
      u1t:"Register & get verified", u1d:"Submit your farmer profile once; an admin verifies your application before full login access.",
      u2t:"Take a clear photo", u2d:"Pick the crop. One leaf, daylight, close up, not blurry.",
      u3t:"Read the disease and guidance", u3d:"View predicted class, confidence, symptoms, treatment steps, and prevention.",
      u4t:"Listen to the advice", u4d:"Choose your language in Settings and press Listen on any mentor reply or result.",
      u5t:"Ask the mentor and your community", u5d:"Describe symptoms to the AI mentor, or chat with approved farmers in your district.",
      u6t:"Use schemes and the market", u6d:"Check Agmarknet & e-NAM rates, explore schemes, and trade directly with nearby farmers.",
      cbTitle:"AI Crop Mentor", cbSub:"Ask questions about crop symptoms, soil nutrition, government schemes, or market portals.",
      cbHeadSub:"Server-side advisory & published knowledge base",
      cdTitle:"Crop Disease Detection", cdSub:"Upload a clear daylight leaf photograph. Predictions are powered by the server Inception CNN model and saved to your history.",
      cdCrop:"Crop", cdTap:"Tap to choose or capture a leaf photo (JPG / PNG / WebP, max 5 MB)", cdBtn:"Analyze Leaf", cdHist:"My Prediction History",
      mpTitle:"My Prediction History", mpNew:"+ New Leaf Diagnosis", mpFilter:"Filter", mpReset:"Reset", mpAll:"All crops",
      lgTitle:"Farmer Sign In", lgSub:"Sign in with your registered email or Farmer ID (CS-XXXXXX). Approved accounts only.", lgId:"Email or Farmer ID", lgPw:"Password", lgBtn:"Sign In",
      rgTitle:"Farmer Registration", rgSub:"Create your CropSathi account. New registrations are reviewed and approved by an administrator before login is enabled.", rgBtn:"Submit for Verification",
      fbTitle:"Farmer Feedback & Support", fbSub:"Share feedback or request assistance from the CropSathi support team.", fbBtn:"Submit Message",
      rsTitle:"Agricultural Resources & Market Portals", rsSub:"Official mandi price portals, government schemes, helpline numbers, and published disease guidance."
    },
    bn: {
      nDash:"ড্যাশবোর্ড", nDiag:"রোগ পরীক্ষা", nAi:"এআই পরামর্শদাতা", nComm:"কমিউনিটি", nSch:"সরকারি প্রকল্প", nPr:"বাজারদর", nUse:"ব্যবহারবিধি",
      nRes:"তথ্যভান্ডার", nHist:"ইতিহাস", nProf:"প্রোফাইল",
      btnLogin:"লগইন", btnReg:"নিবন্ধন", btnAdminLogin:"🛡️ অ্যাডমিন লগইন", btnLogout:"লগআউট",
      mProf:"আমার প্রোফাইল", mDetect:"🔬 রোগ পরীক্ষা", mPreds:"📋 আমার ফলাফল", mFeed:"💬 মতামত ও সহায়তা",
      mLogin:"🔐 কৃষক লগইন", mReg:"📝 কৃষক নিবন্ধন", mRes:"📚 কৃষি তথ্যভান্ডার",
      mSet:"সেটিংস", mThm:"থিম বদলান", mAbt:"সম্পর্কে", mAdmin:"🛡️ অ্যাডমিন পোর্টাল", mSignOut:"🚪 সাইন আউট",
      ft:"ক্রপসাথী এআই · কৃষকদের ফসলের রোগ শনাক্তকরণ ও পরামর্শ প্ল্যাটফর্ম",
      setTitle:"সেটিংস", setLang:"ভাষা", setThresh:"আত্মবিশ্বাসের সীমা:", setClose:"বন্ধ করুন",
      abtTitle:"ক্রপসাথী এআই", abtDesc:"ক্রপসাথী এআই কৃষকদের পাতার রোগ নির্ণয়, বহুভাষিক কৃষি পরামর্শ, কমিউনিটি চ্যাট, সরকারি প্রকল্প এবং এগমার্কনেট/ই-ন্যাম বাজার তথ্যের সাথে যুক্ত করে।",
      vY:"যাচাইকৃত", fid:"কৃষক আইডি", dEd:"সম্পাদনা", dDet:"🔬 রোগ পরীক্ষা করুন", dPreds:"📋 আমার ফলাফল", dOut:"🚪 লগআউট",
      dSet:"আপনার কৃষক প্রোফাইল তৈরি করুন",
      dSub:"পাতার রোগের ফলাফল সংরক্ষণ করতে, গ্রামের চ্যাটে যোগ দিতে এবং বাজার তালিকা পোস্ট করতে অনুমোদিত কৃষক আইডির জন্য নিবন্ধন করুন।",
      dCr:"নিবন্ধন করুন", dSign:"সাইন ইন",
      h1a:"পাতার ছবি তুলুন।", h1b:"রোগ জানুন।",
      hsub:"বাংলা, হিন্দি, মারাঠি, কন্নড় ও ইংরেজিতে বিনামূল্যে ফসলের রোগ সহায়তা। মোবাইল ও কম্পিউটারে সহজেই চলে।",
      cta:"রোগ পরীক্ষা শুরু করুন", regFarmer:"কৃষক হিসেবে নিবন্ধন",
      dtT:"পাতা পরীক্ষা করুন", dtS:"ফসল বাছুন, ছবি দিন, বিশ্লেষণ চাপুন।",
      engReady:"ইঞ্জিন: ইনসেপশন সিএনএন (সার্ভার)", engUnavail:"রোগ নির্ণয় সেবা অনুপলব্ধ",
      dh:"পাতার ছবি তুলতে বা আপলোড করতে ট্যাপ করুন", go:"বিশ্লেষণ করুন", fullDiag:"সম্পূর্ণ রোগ নির্ণয় পৃষ্ঠা", signSave:"ফলাফল সংরক্ষণে সাইন ইন করুন",
      res:"ফলাফল এখানে দেখা যাবে।", btnListen:"🔊 শুনুন",
      aiT:"এআই পরামর্শদাতা", aiS:"রোগ, সার, প্রকল্প বা বাজারদর নিয়ে প্রশ্ন করুন।", aiOn:"কৃষি পরামর্শদাতা · সর্বদা সক্রিয়",
      mHi:"নমস্কার! আমি আপনার কৃষি পরামর্শদাতা। গাছে কী দেখছেন তা বলুন।",
      sc1:"পাতা হলুদ হয়ে যাচ্ছে", sc2:"পাতায় বাদামি দাগ হয়েছে", sc3:"পোকা পাতা খাচ্ছে", sc4:"গাছ ঝিমিয়ে পড়ছে", c2:"কোন প্রকল্প আমার কাজে লাগবে?",
      ask:"আপনার প্রশ্ন লিখুন", aiAutoVoice:"🔊 স্বয়ংক্রিয় কণ্ঠ", aiListening:"শুনছি...",
      cT:"কমিউনিটি", cS:"কাছাকাছি কৃষকদের সাথে কথা বলুন। কৃষক আইডি দিয়ে বন্ধু যোগ করুন।",
      cSignReq:"সাইন ইন প্রয়োজন", cLoading:"চ্যাট লোড হচ্ছে...",
      cAdd:"কৃষক আইডি দিন (CS-XXXXXX)", cJn:"কমিউনিটি চ্যাটে যোগ দিতে অনুমোদিত কৃষক অ্যাকাউন্টে সাইন ইন করুন।",
      cJnFull:"গ্রামের ও কাছাকাছি কৃষকদের চ্যাটে যোগ দিতে অনুমোদিত কৃষক অ্যাকাউন্টে সাইন ইন করুন।",
      cMs:"বার্তা লিখুন", cStore:"তথ্য সংরক্ষিত:", cVGroup:"গ্রাম দল", cChats:"চ্যাট", cNearby:"কাছাকাছি অনুমোদিত কৃষক", cNoMsgs:"এখনও কোনো বার্তা নেই। হ্যালো লিখুন!", cYourDist:"আপনার জেলা",
      sT:"সরকারি প্রকল্প", sS:"ফসলের ক্ষতি, আয় সহায়তা ও প্রাকৃতিক চাষের জন্য সাহায্য। আপডেট দেখতে পোর্টাল খুলুন।",
      opn:"পোর্টাল খুলুন", sN:"নিয়ম ও পরিমাণ পরিবর্তন হতে পারে। সরকারি পোর্টাল বা নিকটস্থ কেভিকে-তে যাচাই করুন।",
      "sch_PM-KISAN":"যোগ্য কৃষকদের ব্যাংক অ্যাকাউন্টে প্রতি বছর ৩ কিস্তিতে ₹2,000 করে মোট ₹6,000 সরাসরি দেওয়া হয়।",
      "sch_PMFBY":"পোকা, রোগ ও আবহাওয়ায় ফসলের ক্ষতির বীমা। ৭২ ঘণ্টার মধ্যে ১৪৪৪৭ নম্বরে জানান।",
      "sch_Kisan Credit Card":"ব্যাংক বা সমবায় সমিতির মাধ্যমে কম সুদে স্বল্পমেয়াদি কৃষি ঋণ।",
      "sch_Soil Health Card":"সার দেওয়ার আগে জমির সঠিক পুষ্টি চাহিদা জানতে বিনামূল্যে মাটি পরীক্ষা।",
      "sch_Natural Farming Mission":"প্রাকৃতিক কৃষি ক্লাস্টার ও জৈব উপকরণ ব্যবহারে সহায়তা। ব্লক কৃষি অফিসে যোগাযোগ করুন।",
      "sch_e-NAM":"সারা ভারতের সংযুক্ত কৃষি মান্ডিতে স্বচ্ছভাবে অনলাইনে ফসল বিক্রি করুন।",
      "sch_Farmers Portal":"প্রকল্প ও পরামর্শের সরকারি পোর্টাল। কিষান কল সেন্টার: 1800-180-1551 (টোল-ফ্রি)।",
      mkT:"বাজারদর", mkS:"কৃষকদের সাথে সরাসরি ফসল, বীজ ও জৈব সার কেনাবেচা করুন।",
      t1:"দর দেখুন", t2:"তালিকা পোস্ট করুন",
      catAll:"সব", catCrop:"🌾 ফসল", catSeed:"🌱 বীজ", catBio:"♻️ জৈব সার", catChem:"🧪 রাসায়নিক সার", catOther:"📦 অন্যান্য",
      mAvg:"গড় প্রস্তাবিত দাম", mAvgEmpty:"এখনও কোনো তালিকা নেই। অনুমোদিত কৃষকরা প্রথম তালিকা পোস্ট করতে পারেন।",
      mEco:"জৈব সার, কম্পোস্ট ও নিম পণ্য ব্যবহার করুন। এগুলো মাটি ও জল রক্ষা করে।",
      mOff:"সরকারি মান্ডি দর:", postItemPh:"পণ্যের নাম (যেমন আলু)", postQtyPh:"পরিমাণ", postPricePh:"একক প্রতি দাম (₹)", postBtn:"তালিকা পোস্ট করুন", postSign:"পণ্য পোস্ট করতে অনুমোদিত কৃষক হিসেবে সাইন ইন করুন।",
      uT:"কীভাবে ব্যবহার করবেন", uS:"ছয়টি সহজ ধাপ।",
      u1t:"নিবন্ধন ও যাচাই করুন", u1d:"একবার কৃষক প্রোফাইল জমা দিন; পূর্ণ প্রবেশের আগে অ্যাডমিন যাচাই করবেন।",
      u2t:"পরিষ্কার ছবি তুলুন", u2d:"ফসল নির্বাচন করুন। দিনের আলোয় একটি পাতার কাছের স্পষ্ট ছবি তুলুন।",
      u3t:"রোগ ও পরামর্শ পড়ুন", u3d:"শনাক্ত করা রোগ, আত্মবিশ্বাস, লক্ষণ, চিকিৎসা ও প্রতিরোধ দেখুন।",
      u4t:"পরামর্শ শুনুন", u4d:"সেটিংস বা উপরের মেনু থেকে ভাষা বাছুন এবং শুনুন বোতামে চাপ দিন।",
      u5t:"পরামর্শদাতা ও কমিউনিটিকে জিজ্ঞাসা করুন", u5d:"এআই পরামর্শদাতাকে লক্ষণ বলুন বা আপনার জেলার কৃষকদের সাথে কথা বলুন।",
      u6t:"প্রকল্প ও বাজার ব্যবহার করুন", u6d:"এগমার্কনেট ও ই-ন্যাম দর দেখুন, প্রকল্প জানুন এবং সরাসরি কেনাবেচা করুন।",
      cbTitle:"এআই কৃষি পরামর্শদাতা", cbSub:"ফসলের লক্ষণ, মাটির পুষ্টি, সরকারি প্রকল্প বা বাজার পোর্টাল সম্পর্কে প্রশ্ন করুন।",
      cbHeadSub:"সার্ভার-ভিত্তিক পরামর্শ ও যাচাইকৃত তথ্যভান্ডার",
      cdTitle:"ফসলের রোগ শনাক্তকরণ", cdSub:"দিনের আলোয় পাতার পরিষ্কার ছবি আপলোড করুন। ফলাফল আপনার ইতিহাসে সংরক্ষিত হবে।",
      cdCrop:"ফসল", cdTap:"পাতার ছবি বেছে নিতে বা তুলতে ট্যাপ করুন (JPG / PNG / WebP, সর্বোচ্চ 5 MB)", cdBtn:"পাতা বিশ্লেষণ করুন", cdHist:"আমার ফলাফলের ইতিহাস",
      mpTitle:"আমার ফলাফলের ইতিহাস", mpNew:"+ নতুন পাতা পরীক্ষা", mpFilter:"ফিল্টার", mpReset:"রিসেট", mpAll:"সব ফসল",
      lgTitle:"কৃষক সাইন ইন", lgSub:"নিবন্ধিত ইমেইল বা কৃষক আইডি (CS-XXXXXX) দিয়ে সাইন ইন করুন।", lgId:"ইমেইল বা কৃষক আইডি", lgPw:"পাসওয়ার্ড", lgBtn:"সাইন ইন",
      rgTitle:"কৃষক নিবন্ধন", rgSub:"আপনার ক্রপসাথী অ্যাকাউন্ট তৈরি করুন। অ্যাডমিন অনুমোদনের পর লগইন চালু হবে।", rgBtn:"যাচাইয়ের জন্য জমা দিন",
      fbTitle:"কৃষক মতামত ও সহায়তা", fbSub:"ক্রপসাথী সহায়তা দলের কাছে মতামত বা সাহায্য পাঠান।", fbBtn:"বার্তা পাঠান",
      rsTitle:"কৃষি তথ্যভান্ডার ও বাজার পোর্টাল", rsSub:"সরকারি মান্ডি পোর্টাল, প্রকল্প, হেল্পলাইন নম্বর এবং প্রকাশিত রোগ নির্দেশিকা।"
    },
    hi: {
      nDash:"डैशबोर्ड", nDiag:"पत्ती जांच", nAi:"एआई सलाहकार", nComm:"समुदाय", nSch:"योजनाएं", nPr:"बाजार भाव", nUse:"उपयोग विधि",
      nRes:"संसाधन", nHist:"इतिहास", nProf:"प्रोफ़ाइल",
      btnLogin:"लॉगिन", btnReg:"पंजीकरण", btnAdminLogin:"🛡️ एडमिन लॉगिन", btnLogout:"लॉगआउट",
      mProf:"मेरी प्रोफ़ाइल", mDetect:"🔬 रोग जांच", mPreds:"📋 मेरी जांचें", mFeed:"💬 प्रतिक्रिया और सहायता",
      mLogin:"🔐 किसान लॉगिन", mReg:"📝 किसान पंजीकरण", mRes:"📚 कृषि संसाधन",
      mSet:"सेटिंग्स", mThm:"थीम बदलें", mAbt:"परिचय", mAdmin:"🛡️ एडमिन पोर्टल", mSignOut:"🚪 साइन आउट",
      ft:"क्रॉपसाथी एआई · किसान फसल रोग पहचान और सलाह मंच",
      setTitle:"सेटिंग्स", setLang:"भाषा", setThresh:"विश्वास सीमा:", setClose:"बंद करें",
      abtTitle:"क्रॉपसाथी एआई", abtDesc:"क्रॉपसाथी एआई किसानों को पत्ती रोग पहचान, बहुभाषी कृषि सलाह, किसान समुदाय, सरकारी योजनाओं और एगमार्कनेट/ई-नाम बाजार से जोड़ता है।",
      vY:"सत्यापित", fid:"किसान आईडी", dEd:"संपादित करें", dDet:"🔬 रोग जांच करें", dPreds:"📋 मेरी जांचें", dOut:"🚪 लॉगआउट",
      dSet:"अपना किसान प्रोफ़ाइल सेट करें",
      dSub:"पत्ती जांच सहेजने, गांव की चैट से जुड़ने और फसल लिस्टिंग डालने के लिए स्वीकृत किसान आईडी हेतु पंजीकरण करें।",
      dCr:"पंजीकरण करें", dSign:"साइन इन",
      h1a:"पत्ती की फोटो लें।", h1b:"रोग पहचानें।",
      hsub:"बंगाली, हिंदी, मराठी, कन्नड़ और अंग्रेजी में मुफ्त फसल रोग सहायता। मोबाइल और कंप्यूटर दोनों पर आसान।",
      cta:"जांच शुरू करें", regFarmer:"किसान के रूप में पंजीकरण",
      dtT:"पत्ती की जांच करें", dtS:"फसल चुनें, फोटो जोड़ें, जांच दबाएं।",
      engReady:"इंजन: इनसेप्शन सीएनएन (सर्वर)", engUnavail:"रोग पहचान सेवा उपलब्ध नहीं",
      dh:"पत्ती की फोटो लेने या अपलोड करने के लिए टैप करें", go:"जांच करें", fullDiag:"पूर्ण जांच पृष्ठ", signSave:"परिणाम सहेजने के लिए साइन इन करें",
      res:"परिणाम यहां दिखेंगे।", btnListen:"🔊 सुनें",
      aiT:"एआई सलाहकार", aiS:"रोग, खाद, योजनाओं या भाव के बारे में पूछें।", aiOn:"फसल सलाहकार · हमेशा उपलब्ध",
      mHi:"नमस्ते! मैं आपका फसल सलाहकार हूँ। बताएं कि पौधे पर क्या दिख रहा है।",
      sc1:"पत्तियां पीली पड़ रही हैं", sc2:"पत्तियों पर भूरे धब्बे हैं", sc3:"कीड़े पत्तियां खा रहे हैं", sc4:"पौधा मुरझा रहा है", c2:"कौन सी योजना मेरी मदद कर सकती है?",
      ask:"अपना प्रश्न लिखें", aiAutoVoice:"🔊 ऑटो आवाज़", aiListening:"सुन रहा हूँ...",
      cT:"समुदाय", cS:"अपने आसपास के किसानों से चैट करें। किसान आईडी से साथी जोड़ें।",
      cSignReq:"साइन इन आवश्यक", cLoading:"चैट लोड हो रही है...",
      cAdd:"किसान आईडी जोड़ें (CS-XXXXXX)", cJn:"समुदाय चैट में शामिल होने के लिए स्वीकृत किसान खाते से साइन इन करें।",
      cJnFull:"गांव और आसपास के किसानों की चैट से जुड़ने के लिए स्वीकृत किसान खाते से साइन इन करें।",
      cMs:"संदेश लिखें", cStore:"डेटा सुरक्षित स्थान:", cVGroup:"गांव समूह", cChats:"चैट्स", cNearby:"आसपास के स्वीकृत किसान", cNoMsgs:"अभी कोई संदेश नहीं। नमस्ते लिखें!", cYourDist:"आपका जिला",
      sT:"सरकारी योजनाएं", sS:"फसल नुकसान, आय सहायता और प्राकृतिक खेती के लिए मदद। जानकारी के लिए पोर्टल खोलें।",
      opn:"पोर्टल खोलें", sN:"नियम और राशि बदल सकते हैं। आधिकारिक पोर्टल या नजदीकी केवीके में पुष्टि करें।",
      "sch_PM-KISAN":"पात्र किसानों के बैंक खाते में प्रति वर्ष 3 किस्तों में ₹2,000 (कुल ₹6,000) सीधे भेजे जाते हैं।",
      "sch_PMFBY":"कीट, रोग और मौसम से फसल नुकसान का बीमा। 72 घंटे के भीतर 14447 पर सूचना दें।",
      "sch_Kisan Credit Card":"बैंक या पैक्स के माध्यम से कम ब्याज पर अल्पकालिक फसल ऋण।",
      "sch_Soil Health Card":"खाद डालने से पहले सही पोषक तत्व जानने हेतु मुफ्त मिट्टी जांच।",
      "sch_Natural Farming Mission":"प्राकृतिक खेती क्लस्टर और जैव-आदान के लिए सहायता। अपने ब्लॉक कृषि कार्यालय से पूछें।",
      "sch_e-NAM":"देश भर की जुड़ी हुई कृषि मंडियों में पारदर्शी तरीके से ऑनलाइन उपज बेचें।",
      "sch_Farmers Portal":"योजनाओं और सलाह का आधिकारिक पोर्टल। किसान कॉल सेंटर: 1800-180-1551 (टोल-फ्री)।",
      mkT:"बाजार भाव", mkS:"किसानों से सीधे फसल, बीज और जैव खाद खरीदें-बेचें।",
      t1:"भाव देखें", t2:"लिस्टिंग डालें",
      catAll:"सभी", catCrop:"🌾 फसल", catSeed:"🌱 बीज", catBio:"♻️ जैव खाद", catChem:"🧪 रासायनिक खाद", catOther:"📦 अन्य",
      mAvg:"औसत मांग भाव", mAvgEmpty:"अभी कोई लिस्टिंग नहीं। स्वीकृत किसान पहली लिस्टिंग डाल सकते हैं।",
      mEco:"जैव खाद, कंपोस्ट और नीम उत्पाद चुनें। ये मिट्टी और पानी की रक्षा करते हैं।",
      mOff:"आधिकारिक मंडी भाव:", postItemPh:"वस्तु (जैसे आलू)", postQtyPh:"मात्रा", postPricePh:"प्रति इकाई भाव (₹)", postBtn:"लिस्टिंग डालें", postSign:"लिस्टिंग डालने के लिए स्वीकृत किसान के रूप में साइन इन करें।",
      uT:"कैसे उपयोग करें", uS:"छह आसान चरण।",
      u1t:"पंजीकरण और सत्यापन करें", u1d:"एक बार किसान प्रोफ़ाइल जमा करें; पूर्ण लॉगिन से पहले एडमिन सत्यापन होगा।",
      u2t:"साफ फोटो लें", u2d:"फसल चुनें। दिन के उजाले में एक पत्ती की पास से साफ फोटो लें।",
      u3t:"रोग और सलाह पढ़ें", u3d:"पहचाना गया रोग, विश्वास प्रतिशत, लक्षण, उपचार और रोकथाम देखें।",
      u4t:"सलाह सुनें", u4d:"सेटिंग्स या ऊपर से अपनी भाषा चुनें और किसी भी उत्तर पर सुनें दबाएं।",
      u5t:"सलाहकार और समुदाय से पूछें", u5d:"एआई सलाहकार को लक्षण बताएं या अपने जिले के किसानों से चैट करें।",
      u6t:"योजनाओं और बाजार का लाभ लें", u6d:"एगमार्कनेट और ई-नाम भाव देखें, योजनाएं जानें और सीधे व्यापार करें।",
      cbTitle:"एआई फसल सलाहकार", cbSub:"फसल के लक्षण, मिट्टी पोषण, सरकारी योजनाओं या मंडी पोर्टल के बारे में पूछें।",
      cbHeadSub:"सर्वर आधारित सलाह और सत्यापित ज्ञान भंडार",
      cdTitle:"फसल रोग पहचान", cdSub:"दिन के उजाले में पत्ती की साफ फोटो अपलोड करें। परिणाम इतिहास में सहेजे जाएंगे।",
      cdCrop:"फसल", cdTap:"पत्ती की फोटो चुनने या खींचने के लिए टैप करें (JPG / PNG / WebP, अधिकतम 5 MB)", cdBtn:"पत्ती की जांच करें", cdHist:"मेरा जांच इतिहास",
      mpTitle:"मेरा जांच इतिहास", mpNew:"+ नई पत्ती जांच", mpFilter:"फ़िल्टर", mpReset:"रीसेट", mpAll:"सभी फसलें",
      lgTitle:"किसान साइन इन", lgSub:"पंजीकृत ईमेल या किसान आईडी (CS-XXXXXX) से साइन इन करें।", lgId:"ईमेल या किसान आईडी", lgPw:"पासवर्ड", lgBtn:"साइन इन",
      rgTitle:"किसान पंजीकरण", rgSub:"अपना क्रॉपसाथी खाता बनाएं। एडमिन स्वीकृति के बाद लॉगिन शुरू होगा।", rgBtn:"सत्यापन के लिए भेजें",
      fbTitle:"किसान प्रतिक्रिया और सहायता", fbSub:"क्रॉपसाथी सहायता टीम को अपनी प्रतिक्रिया या समस्या भेजें।", fbBtn:"संदेश भेजें",
      rsTitle:"कृषि संसाधन और मंडी पोर्टल", rsSub:"आधिकारिक मंडी भाव पोर्टल, सरकारी योजनाएं, हेल्पलाइन नंबर और रोग दिशानिर्देश।"
    },
    mr: {
      nDash:"डॅशबोर्ड", nDiag:"तपासणी", nAi:"एआय सल्लागार", nComm:"समुदाय", nSch:"योजना", nPr:"बाजारभाव", nUse:"वापर पद्धत",
      nRes:"माहिती", nHist:"इतिहास", nProf:"प्रोफाइल",
      btnLogin:"लॉगिन", btnReg:"नोंदणी", btnAdminLogin:"🛡️ अ‍ॅडमिन लॉगिन", btnLogout:"लॉगआउट",
      mProf:"माझे प्रोफाइल", mDetect:"🔬 रोग तपासणी", mPreds:"📋 माझे अंदाज", mFeed:"💬 अभिप्राय व मदत",
      mLogin:"🔐 शेतकरी लॉगिन", mReg:"📝 शेतकरी नोंदणी", mRes:"📚 कृषी संसाधने",
      mSet:"सेटिंग्ज", mThm:"थीम बदला", mAbt:"माहिती", mAdmin:"🛡️ अ‍ॅडमिन पोर्टल", mSignOut:"🚪 बाहेर पडा",
      ft:"क्रॉपसाथी एआय · शेतकरी पीक रोग ओळख व सल्ला व्यासपीठ",
      setTitle:"सेटिंग्ज", setLang:"भाषा", setThresh:"विश्वास मर्यादा:", setClose:"बंद करा",
      abtTitle:"क्रॉपसाथी एआय", abtDesc:"क्रॉपसाथी एआय शेतकऱ्यांना पानांचे रोग निदान, बहुभाषिक सल्ला, शेतकरी समुदाय, शासकीय योजना आणि अ‍ॅगमार्कनेट/ई-नाम बाजाराशी जोडते.",
      vY:"पडताळलेले", fid:"शेतकरी आयडी", dEd:"संपादित करा", dDet:"🔬 रोग तपासा", dPreds:"📋 माझे निकाल", dOut:"🚪 लॉगआउट",
      dSet:"तुमचे शेतकरी प्रोफाइल तयार करा",
      dSub:"पानांचे निदान जतन करण्यासाठी, गाव गटात बोलण्यासाठी आणि माल विक्रीसाठी मंजूर शेतकरी आयडीची नोंदणी करा.",
      dCr:"नोंदणी करा", dSign:"साइन इन",
      h1a:"पानाचा फोटो काढा.", h1b:"रोग ओळखा.",
      hsub:"बंगाली, हिंदी, मराठी, कन्नड आणि इंग्रजीमध्ये मोफत पीक रोग मदत. मोबाईल व संगणकावर सोपे.",
      cta:"तपासणी सुरू करा", regFarmer:"शेतकरी म्हणून नोंदणी",
      dtT:"पानाची तपासणी करा", dtS:"पीक निवडा, फोटो जोडा, तपासा दाबा.",
      engReady:"इंजिन: इनसेप्शन सीएनएन (सर्व्हर)", engUnavail:"निदान सेवा उपलब्ध नाही",
      dh:"पानाचा फोटो काढण्यासाठी किंवा निवडण्यासाठी टॅप करा", go:"तपासा", fullDiag:"संपूर्ण निदान पान", signSave:"निकाल जतन करण्यासाठी साइन इन करा",
      res:"निकाल येथे दिसतील.", btnListen:"🔊 ऐका",
      aiT:"एआय सल्लागार", aiS:"रोग, खत, योजना किंवा बाजारभावाबद्दल विचारा.", aiOn:"पीक सल्लागार · नेहमी उपलब्ध",
      mHi:"नमस्कार! मी तुमचा पीक सल्लागार आहे. झाडावर काय दिसते ते सांगा.",
      sc1:"पाने पिवळी पडत आहेत", sc2:"पानांवर तपकिरी डाग आहेत", sc3:"कीड पाने खात आहे", sc4:"झाड कोमेजत आहे", c2:"कोणती योजना मला मदत करेल?",
      ask:"तुमचा प्रश्न लिहा", aiAutoVoice:"🔊 ऑटो आवाज", aiListening:"ऐकत आहे...",
      cT:"समुदाय", cS:"जवळच्या शेतकऱ्यांशी बोला. शेतकरी आयडीने मित्र जोडा.",
      cSignReq:"साइन इन आवश्यक", cLoading:"चॅट लोड होत आहे...",
      cAdd:"शेतकरी आयडी टाका (CS-XXXXXX)", cJn:"समुदाय चॅटसाठी मंजूर शेतकरी खात्यातून साइन इन करा.",
      cJnFull:"गाव आणि जवळच्या शेतकऱ्यांच्या चॅटसाठी मंजूर शेतकरी खात्यातून साइन इन करा.",
      cMs:"संदेश लिहा", cStore:"डेटा जतन ठिकाण:", cVGroup:"गाव गट", cChats:"चॅट्स", cNearby:"जवळचे मंजूर शेतकरी", cNoMsgs:"अजून संदेश नाहीत. नमस्कार लिहा!", cYourDist:"तुमचा जिल्हा",
      sT:"शासकीय योजना", sS:"पीक नुकसान, उत्पन्न मदत व नैसर्गिक शेतीसाठी सहाय्य. माहितीसाठी पोर्टल उघडा.",
      opn:"पोर्टल उघडा", sN:"नियम व रक्कम बदलू शकतात. अधिकृत पोर्टल किंवा केव्हीकेमध्ये खात्री करा.",
      "sch_PM-KISAN":"पात्र शेतकऱ्यांच्या बँक खात्यात वर्षाला ३ हप्त्यांत ₹2,000 प्रमाणे ₹6,000 थेट जमा होतात.",
      "sch_PMFBY":"कीड, रोग व हवामानामुळे पीक नुकसानीचे संरक्षण. ७२ तासांत 14447 वर कळवा.",
      "sch_Kisan Credit Card":"बँक किंवा सोसायटीमार्फत कमी व्याजात अल्पमुदतीचे पीक कर्ज.",
      "sch_Soil Health Card":"खत देण्यापूर्वी मातीची नेमकी गरज समजण्यासाठी मोफत माती तपासणी.",
      "sch_Natural Farming Mission":"नैसर्गिक शेती गट आणि जैविक निविष्ठांसाठी मदत. तालुका कृषी कार्यालयात विचारा.",
      "sch_e-NAM":"देशभरातील जोडलेल्या कृषी बाजार समित्यांमध्ये पारदर्शक ऑनलाइन विक्री करा.",
      "sch_Farmers Portal":"योजना व सल्ल्यांचे अधिकृत पोर्टल. किसान कॉल सेंटर: 1800-180-1551 (टोल-फ्री).",
      mkT:"बाजारभाव", mkS:"शेतकऱ्यांशी थेट पीक, बियाणे व जैविक खते खरेदी-विक्री करा.",
      t1:"भाव पहा", t2:"विक्री पोस्ट करा",
      catAll:"सर्व", catCrop:"🌾 पीक", catSeed:"🌱 बियाणे", catBio:"♻️ जैव खत", catChem:"🧪 रासायनिक खत", catOther:"📦 इतर",
      mAvg:"सरासरी अपेक्षित दर", mAvgEmpty:"अजून नोंदी नाहीत. मंजूर शेतकरी पहिली नोंद करू शकतात.",
      mEco:"जैव खत, कंपोस्ट व निंबोळी उत्पादने वापरा. ती माती व पाणी जपतात.",
      mOff:"अधिकृत मंडी दर:", postItemPh:"माल (उदा. बटाटा)", postQtyPh:"प्रमाण", postPricePh:"प्रति युनिट दर (₹)", postBtn:"नोंद पोस्ट करा", postSign:"नोंद टाकण्यासाठी मंजूर शेतकरी म्हणून साइन इन करा.",
      uT:"कसे वापरावे", uS:"सहा सोपे टप्पे.",
      u1t:"नोंदणी व पडताळणी करा", u1d:"एकदा शेतकरी माहिती भरा; पूर्ण प्रवेशापूर्वी अ‍ॅडमिन तपासणी करतील.",
      u2t:"स्पष्ट फोटो काढा", u2d:"पीक निवडा. दिवसाच्या प्रकाशात एका पानाचा जवळचा स्पष्ट फोटो घ्या.",
      u3t:"रोग व सल्ला वाचा", u3d:"ओळखलेला रोग, अचूकता, लक्षणे, उपाय व प्रतिबंध पहा.",
      u4t:"सल्ला ऐका", u4d:"सेटिंग्ज किंवा वरच्या मेनूमधून भाषा निवडा आणि ऐका बटण दाबा.",
      u5t:"सल्लागार व समुदायाला विचारा", u5d:"एआय सल्लागाराला लक्षणे सांगा किंवा जिल्ह्यातील शेतकऱ्यांशी बोला.",
      u6t:"योजना व बाजाराचा वापर करा", u6d:"अ‍ॅगमार्कनेट व ई-नाम दर पहा, योजना तपासा आणि थेट व्यापार करा.",
      cbTitle:"एआय पीक सल्लागार", cbSub:"पिकाची लक्षणे, मातीचे पोषण, शासकीय योजना किंवा बाजार पोर्टलबद्दल विचारा.",
      cbHeadSub:"सर्व्हर आधारित सल्ला व तपासलेला ज्ञानसंग्रह",
      cdTitle:"पीक रोग ओळख", cdSub:"दिवसाच्या प्रकाशात पानाचा स्पष्ट फोटो अपलोड करा. निकाल इतिहासात जतन होतील.",
      cdCrop:"पीक", cdTap:"पानाचा फोटो निवडण्यासाठी किंवा काढण्यासाठी टॅप करा (JPG / PNG / WebP, कमाल 5 MB)", cdBtn:"पानाची तपासणी करा", cdHist:"माझा तपासणी इतिहास",
      mpTitle:"माझा तपासणी इतिहास", mpNew:"+ नवीन तपासणी", mpFilter:"फिल्टर", mpReset:"रीसेट", mpAll:"सर्व पिके",
      lgTitle:"शेतकरी साइन इन", lgSub:"नोंदणीकृत ईमेल किंवा शेतकरी आयडी (CS-XXXXXX) वापरून साइन इन करा.", lgId:"ईमेल किंवा शेतकरी आयडी", lgPw:"पासवर्ड", lgBtn:"साइन इन",
      rgTitle:"शेतकरी नोंदणी", rgSub:"तुमचे क्रॉपसाथी खाते तयार करा. अ‍ॅडमिन मंजुरीनंतर लॉगिन सुरू होईल.", rgBtn:"पडताळणीसाठी पाठवा",
      fbTitle:"शेतकरी अभिप्राय व मदत", fbSub:"क्रॉपसाथी मदत पथकाला अभिप्राय किंवा विनंती पाठवा.", fbBtn:"संदेश पाठवा",
      rsTitle:"कृषी संसाधने व बाजार पोर्टल", rsSub:"अधिकृत मंडी दर पोर्टल, शासकीय योजना, हेल्पलाइन आणि रोग मार्गदर्शन."
    },
    kn: {
      nDash:"ಡ್ಯಾಶ್‌ಬೋರ್ಡ್", nDiag:"ರೋಗ ಪತ್ತೆ", nAi:"ಎಐ ಸಲಹೆಗಾರ", nComm:"ಸಮುದಾಯ", nSch:"ಯೋಜನೆಗಳು", nPr:"ಮಾರುಕಟ್ಟೆ", nUse:"ಬಳಕೆ ವಿಧಾನ",
      nRes:"ಸಂಪನ್ಮೂಲಗಳು", nHist:"ಇತಿಹಾಸ", nProf:"ಪ್ರೊಫೈಲ್",
      btnLogin:"ಲಾಗಿನ್", btnReg:"ನೋಂದಣಿ", btnAdminLogin:"🛡️ ಅಡ್ಮಿನ್ ಲಾಗಿನ್", btnLogout:"ಲಾಗೌಟ್",
      mProf:"ನನ್ನ ಪ್ರೊಫೈಲ್", mDetect:"🔬 ರೋಗ ಪತ್ತೆ", mPreds:"📋 ನನ್ನ ಫಲಿತಾಂಶಗಳು", mFeed:"💬 ಪ್ರತಿಕ್ರಿಯೆ ಮತ್ತು ನೆರವು",
      mLogin:"🔐 ರೈತ ಲಾಗಿನ್", mReg:"📝 ರೈತ ನೋಂದಣಿ", mRes:"📚 ಕೃಷಿ ಸಂಪನ್ಮೂಲಗಳು",
      mSet:"ಸೆಟ್ಟಿಂಗ್‌ಗಳು", mThm:"ಥೀಮ್ ಬದಲಿಸಿ", mAbt:"ಮಾಹಿತಿ", mAdmin:"🛡️ ಅಡ್ಮಿನ್ ಪೋರ್ಟಲ್", mSignOut:"🚪 ಸೈನ್ ಔಟ್",
      ft:"ಕ್ರಾಪ್‌ಸಾಥಿ ಎಐ · ರೈತರ ಬೆಳೆ ರೋಗ ಪತ್ತೆ ಮತ್ತು ಸಲಹಾ ವೇದಿಕೆ",
      setTitle:"ಸೆಟ್ಟಿಂಗ್‌ಗಳು", setLang:"ಭಾಷೆ", setThresh:"ನಂಬಿಕೆ ಮಿತಿ:", setClose:"ಮುಚ್ಚಿ",
      abtTitle:"ಕ್ರಾಪ್‌ಸಾಥಿ ಎಐ", abtDesc:"ಕ್ರಾಪ್‌ಸಾಥಿ ಎಐ ರೈತರನ್ನು ಎಲೆ ರೋಗ ಪತ್ತೆ, ಬಹುಭಾಷಾ ಕೃಷಿ ಸಲಹೆ, ರೈತ ಸಮುದಾಯ, ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಮತ್ತು ಅಗ್ಮಾರ್ಕ್‌ನೆಟ್/ಇ-ನ್ಯಾಮ್ ಮಾರುಕಟ್ಟೆಯೊಂದಿಗೆ ಸಂಪರ್ಕಿಸುತ್ತದೆ.",
      vY:"ಪರಿಶೀಲಿತ", fid:"ರೈತ ಐಡಿ", dEd:"ತಿದ್ದುಪಡಿ", dDet:"🔬 ರೋಗ ಪರೀಕ್ಷಿಸಿ", dPreds:"📋 ನನ್ನ ಫಲಿತಾಂಶಗಳು", dOut:"🚪 ಲಾಗೌಟ್",
      dSet:"ನಿಮ್ಮ ರೈತ ಪ್ರೊಫೈಲ್ ರಚಿಸಿ",
      dSub:"ಎಲೆ ಪರೀಕ್ಷೆಗಳನ್ನು ಉಳಿಸಲು, ಗ್ರಾಮ ಚಾಟ್ ಸೇರಲು ಮತ್ತು ಮಾರಾಟ ಪಟ್ಟಿ ಪೋಸ್ಟ್ ಮಾಡಲು ಅನುಮೋದಿತ ರೈತ ಐಡಿಗಾಗಿ ನೋಂದಾಯಿಸಿ.",
      dCr:"ನೋಂದಾಯಿಸಿ", dSign:"ಸೈನ್ ಇನ್",
      h1a:"ಎಲೆಯ ಫೋಟೋ ತೆಗೆಯಿರಿ.", h1b:"ರೋಗ ಗುರುತಿಸಿ.",
      hsub:"ಬಂಗಾಳಿ, ಹಿಂದಿ, ಮರಾಠಿ, ಕನ್ನಡ ಮತ್ತು ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಉಚಿತ ಬೆಳೆ ರೋಗ ನೆರವು. ಮೊಬೈಲ್ ಮತ್ತು ಕಂಪ್ಯೂಟರ್‌ನಲ್ಲಿ ಸುಲಭ.",
      cta:"ಪತ್ತೆ ಪ್ರಾರಂಭಿಸಿ", regFarmer:"ರೈತರಾಗಿ ನೋಂದಾಯಿಸಿ",
      dtT:"ಎಲೆಯನ್ನು ಪರೀಕ್ಷಿಸಿ", dtS:"ಬೆಳೆ ಆಯ್ಕೆ ಮಾಡಿ, ಫೋಟೋ ಸೇರಿಸಿ, ವಿಶ್ಲೇಷಿಸಿ ಒತ್ತಿ.",
      engReady:"ಎಂಜಿನ್: ಇನ್ಸೆಪ್ಶನ್ ಸಿಎನ್ಎನ್ (ಸರ್ವರ್)", engUnavail:"ಪತ್ತೆ ಸೇವೆ ಲಭ್ಯವಿಲ್ಲ",
      dh:"ಎಲೆಯ ಫೋಟೋ ತೆಗೆಯಲು ಅಥವಾ ಅಪ್‌ಲೋಡ್ ಮಾಡಲು ಟ್ಯಾಪ್ ಮಾಡಿ", go:"ವಿಶ್ಲೇಷಿಸಿ", fullDiag:"ಪೂರ್ಣ ಪರೀಕ್ಷಾ ಪುಟ", signSave:"ಫಲಿತಾಂಶ ಉಳಿಸಲು ಸೈನ್ ಇನ್ ಮಾಡಿ",
      res:"ಫಲಿತಾಂಶಗಳು ಇಲ್ಲಿ ಕಾಣುತ್ತವೆ.", btnListen:"🔊 ಕೇಳಿ",
      aiT:"ಎಐ ಸಲಹೆಗಾರ", aiS:"ರೋಗ, ಗೊಬ್ಬರ, ಯೋಜನೆಗಳು ಅಥವಾ ಬೆಲೆಗಳ ಬಗ್ಗೆ ಕೇಳಿ.", aiOn:"ಬೆಳೆ ಸಲಹೆಗಾರ · ಸದಾ ಲಭ್ಯ",
      mHi:"ನಮಸ್ಕಾರ! ನಾನು ನಿಮ್ಮ ಬೆಳೆ ಸಲಹೆಗಾರ. ಗಿಡದ ಮೇಲೆ ಏನು ಕಾಣುತ್ತಿದೆ ಎಂದು ಹೇಳಿ.",
      sc1:"ಎಲೆಗಳು ಹಳದಿ ಬಣ್ಣಕ್ಕೆ ತಿರುಗುತ್ತಿವೆ", sc2:"ಎಲೆಗಳ ಮೇಲೆ ಕಂದು ಚುಕ್ಕೆಗಳಿವೆ", sc3:"ಕೀಟಗಳು ಎಲೆಗಳನ್ನು ತಿನ್ನುತ್ತಿವೆ", sc4:"ಗಿಡ ಬಾಡುತ್ತಿದೆ", c2:"ನನಗೆ ಯಾವ ಯೋಜನೆ ಸಹಾಯ ಮಾಡುತ್ತದೆ?",
      ask:"ನಿಮ್ಮ ಪ್ರಶ್ನೆಯನ್ನು ಟೈಪ್ ಮಾಡಿ", aiAutoVoice:"🔊 ಸ್ವಯಂ ಧ್ವನಿ", aiListening:"ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದೆ...",
      cT:"ಸಮುದಾಯ", cS:"ನಿಮ್ಮ ಸುತ್ತಮುತ್ತಲಿನ ರೈತರೊಂದಿಗೆ ಚಾಟ್ ಮಾಡಿ. ರೈತ ಐಡಿ ಮೂಲಕ ಸ್ನೇಹಿತರನ್ನು ಸೇರಿಸಿ.",
      cSignReq:"ಸೈನ್ ಇನ್ ಅಗತ್ಯ", cLoading:"ಚಾಟ್ ಲೋಡ್ ಆಗುತ್ತಿದೆ...",
      cAdd:"ರೈತ ಐಡಿ ಸೇರಿಸಿ (CS-XXXXXX)", cJn:"ಸಮುದಾಯ ಚಾಟ್ ಸೇರಲು ಅನುಮೋದಿತ ರೈತ ಖಾತೆಯಿಂದ ಸೈನ್ ಇನ್ ಮಾಡಿ.",
      cJnFull:"ಗ್ರಾಮ ಮತ್ತು ಸುತ್ತಮುತ್ತಲಿನ ರೈತರ ಚಾಟ್ ಸೇರಲು ಅನುಮೋದಿತ ರೈತ ಖಾತೆಯಿಂದ ಸೈನ್ ಇನ್ ಮಾಡಿ.",
      cMs:"ಸಂದೇಶ ಟೈಪ್ ಮಾಡಿ", cStore:"ಮಾಹಿತಿ ಉಳಿಸಿರುವ ಸ್ಥಳ:", cVGroup:"ಗ್ರಾಮ ಗುಂಪು", cChats:"ಚಾಟ್‌ಗಳು", cNearby:"ಸುತ್ತಮುತ್ತಲಿನ ಅನುಮೋದಿತ ರೈತರು", cNoMsgs:"ಇನ್ನೂ ಸಂದೇಶಗಳಿಲ್ಲ. ನಮಸ್ಕಾರ ತಿಳಿಸಿ!", cYourDist:"ನಿಮ್ಮ ಜಿಲ್ಲೆ",
      sT:"ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು", sS:"ಬೆಳೆ ನಷ್ಟ, ಆದಾಯ ನೆರವು ಮತ್ತು ನೈಸರ್ಗಿಕ ಕೃಷಿಗೆ ಸಹಾಯ. ಮಾಹಿತಿಗಾಗಿ ಪೋರ್ಟಲ್ ತೆರೆಯಿರಿ.",
      opn:"ಪೋರ್ಟಲ್ ತೆರೆಯಿರಿ", sN:"ನಿಯಮಗಳು ಮತ್ತು ಮೊತ್ತ ಬದಲಾಗಬಹುದು. ಅಧಿಕೃತ ಪೋರ್ಟಲ್ ಅಥವಾ ಕೆವಿಕೆಯಲ್ಲಿ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
      "sch_PM-KISAN":"ಅರ್ಹ ರೈತರ ಬ್ಯಾಂಕ್ ಖಾತೆಗೆ ವರ್ಷಕ್ಕೆ 3 ಕಂತುಗಳಲ್ಲಿ ₹2,000 ರಂತೆ ₹6,000 ನೇರವಾಗಿ ಜಮೆಯಾಗುತ್ತದೆ.",
      "sch_PMFBY":"ಕೀಟ, ರೋಗ ಮತ್ತು ಹವಾಮಾನದಿಂದ ಬೆಳೆ ನಷ್ಟಕ್ಕೆ ವಿಮೆ. 72 ಗಂಟೆಗಳೊಳಗೆ 14447 ಗೆ ತಿಳಿಸಿ.",
      "sch_Kisan Credit Card":"ಬ್ಯಾಂಕ್ ಅಥವಾ ಪ್ಯಾಕ್ಸ್ ಮೂಲಕ ಕಡಿಮೆ ಬಡ್ಡಿಯ ಅಲ್ಪಾವಧಿ ಬೆಳೆ ಸಾಲ.",
      "sch_Soil Health Card":"ಗೊಬ್ಬರ ಹಾಕುವ ಮೊದಲು ಮಣ್ಣಿನ ಪೋಷಕಾಂಶ ತಿಳಿಯಲು ಉಚಿತ ಮಣ್ಣು ಪರೀಕ್ಷೆ.",
      "sch_Natural Farming Mission":"ನೈಸರ್ಗಿಕ ಕೃಷಿ ಗುಂಪು ಮತ್ತು ಜೈವಿಕ ಪರಿಕರಗಳಿಗೆ ನೆರವು. ನಿಮ್ಮ ಬ್ಲಾಕ್ ಕೃಷಿ ಕಚೇರಿಯಲ್ಲಿ ಕೇಳಿ.",
      "sch_e-NAM":"ಭಾರತದಾದ್ಯಂತ ಸಂಪರ್ಕಿತ ಕೃಷಿ ಮಂಡಿಗಳಲ್ಲಿ ಪಾರದರ್ಶಕವಾಗಿ ಆನ್‌ಲೈನ್ ಮಾರಾಟ ಮಾಡಿ.",
      "sch_Farmers Portal":"ಯೋಜನೆಗಳು ಮತ್ತು ಸಲಹೆಗಳ ಅಧಿಕೃತ ಪೋರ್ಟಲ್. ಕಿಸಾನ್ ಕಾಲ್ ಸೆಂಟರ್: 1800-180-1551 (ಟೋಲ್-ಫ್ರೀ).",
      mkT:"ಮಾರುಕಟ್ಟೆ", mkS:"ರೈತರೊಂದಿಗೆ ನೇರವಾಗಿ ಬೆಳೆ, ಬೀಜ ಮತ್ತು ಜೈವಿಕ ಗೊಬ್ಬರ ಖರೀದಿಸಿ-ಮಾರಾಟ ಮಾಡಿ.",
      t1:"ಬೆಲೆ ನೋಡಿ", t2:"ಪಟ್ಟಿ ಪೋಸ್ಟ್ ಮಾಡಿ",
      catAll:"ಎಲ್ಲಾ", catCrop:"🌾 ಬೆಳೆ", catSeed:"🌱 ಬೀಜ", catBio:"♻️ ಜೈವಿಕ ಗೊಬ್ಬರ", catChem:"🧪 ರಾಸಾಯನಿಕ ಗೊಬ್ಬರ", catOther:"📦 ಇತರೆ",
      mAvg:"ಸರಾಸರಿ ನಿರೀಕ್ಷಿತ ಬೆಲೆ", mAvgEmpty:"ಇನ್ನೂ ಪಟ್ಟಿಗಳಿಲ್ಲ. ಅನುಮೋದಿತ ರೈತರು ಮೊದಲ ಪಟ್ಟಿ ಪೋಸ್ಟ್ ಮಾಡಬಹುದು.",
      mEco:"ಜೈವಿಕ ಗೊಬ್ಬರ, ಕಂಪೋಸ್ಟ್ ಮತ್ತು ಬೇವಿನ ಉತ್ಪನ್ನಗಳನ್ನು ಬಳಸಿ. ಇವು ಮಣ್ಣು ಮತ್ತು ನೀರನ್ನು ರಕ್ಷಿಸುತ್ತವೆ.",
      mOff:"ಅಧಿಕೃತ ಮಂಡಿ ದರಗಳು:", postItemPh:"ವಸ್ತು (ಉದಾ. ಆಲೂಗಡ್ಡೆ)", postQtyPh:"ಪ್ರಮಾಣ", postPricePh:"ಪ್ರತಿ ಘಟಕದ ಬೆಲೆ (₹)", postBtn:"ಪಟ್ಟಿ ಪೋಸ್ಟ್ ಮಾಡಿ", postSign:"ಪಟ್ಟಿ ಪೋಸ್ಟ್ ಮಾಡಲು ಅನುಮೋದಿತ ರೈತರಾಗಿ ಸೈನ್ ಇನ್ ಮಾಡಿ.",
      uT:"ಹೇಗೆ ಬಳಸುವುದು", uS:"ಆರು ಸರಳ ಹಂತಗಳು.",
      u1t:"ನೋಂದಾಯಿಸಿ ಮತ್ತು ಪರಿಶೀಲಿಸಿ", u1d:"ಒಮ್ಮೆ ರೈತ ಪ್ರೊಫೈಲ್ ಸಲ್ಲಿಸಿ; ಪೂರ್ಣ ಪ್ರವೇಶಕ್ಕೂ ಮುನ್ನ ಅಡ್ಮಿನ್ ಪರಿಶೀಲಿಸುತ್ತಾರೆ.",
      u2t:"ಸ್ಪಷ್ಟ ಫೋಟೋ ತೆಗೆಯಿರಿ", u2d:"ಬೆಳೆ ಆಯ್ಕೆ ಮಾಡಿ. ಹಗಲು ಬೆಳಕಿನಲ್ಲಿ ಒಂದು ಎಲೆಯ ಹತ್ತಿರದ ಸ್ಪಷ್ಟ ಫೋಟೋ ತೆಗೆಯಿರಿ.",
      u3t:"ರೋಗ ಮತ್ತು ಸಲಹೆ ಓದಿ", u3d:"ಗುರುತಿಸಿದ ರೋಗ, ನಂಬಿಕೆ ಶೇಕಡಾವಾರು, ಲಕ್ಷಣಗಳು, ಚಿಕಿತ್ಸೆ ಮತ್ತು ತಡೆಗಟ್ಟುವಿಕೆ ನೋಡಿ.",
      u4t:"ಸಲಹೆ ಕೇಳಿ", u4d:"ಸೆಟ್ಟಿಂಗ್‌ಗಳು ಅಥವಾ ಮೇಲಿನ ಆಯ್ಕೆಯಿಂದ ಭಾಷೆ ಆರಿಸಿ ಮತ್ತು ಕೇಳಿ ಬಟನ್ ಒತ್ತಿ.",
      u5t:"ಸಲಹೆಗಾರ ಮತ್ತು ಸಮುದಾಯವನ್ನು ಕೇಳಿ", u5d:"ಎಐ ಸಲಹೆಗಾರರಿಗೆ ಲಕ್ಷಣಗಳನ್ನು ತಿಳಿಸಿ ಅಥವಾ ಜಿಲ್ಲೆಯ ರೈತರೊಂದಿಗೆ ಚಾಟ್ ಮಾಡಿ.",
      u6t:"ಯೋಜನೆಗಳು ಮತ್ತು ಮಾರುಕಟ್ಟೆ ಬಳಸಿ", u6d:"ಅಗ್ಮಾರ್ಕ್‌ನೆಟ್ ಮತ್ತು ಇ-ನ್ಯಾಮ್ ದರ ನೋಡಿ, ಯೋಜನೆಗಳನ್ನು ತಿಳಿದು ನೇರ ವ್ಯಾಪಾರ ಮಾಡಿ.",
      cbTitle:"ಎಐ ಬೆಳೆ ಸಲಹೆಗಾರ", cbSub:"ಬೆಳೆ ಲಕ್ಷಣಗಳು, ಮಣ್ಣಿನ ಪೋಷಣೆ, ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಅಥವಾ ಮಾರುಕಟ್ಟೆ ಪೋರ್ಟಲ್‌ಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      cbHeadSub:"ಸರ್ವರ್ ಆಧಾರಿತ ಸಲಹೆ ಮತ್ತು ಪರಿಶೀಲಿತ ಜ್ಞಾನ ಕೋಶ",
      cdTitle:"ಬೆಳೆ ರೋಗ ಪತ್ತೆ", cdSub:"ಹಗಲು ಬೆಳಕಿನಲ್ಲಿ ಎಲೆಯ ಸ್ಪಷ್ಟ ಫೋಟೋ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ. ಫಲಿತಾಂಶಗಳು ಇತಿಹಾಸದಲ್ಲಿ ಉಳಿಯುತ್ತವೆ.",
      cdCrop:"ಬೆಳೆ", cdTap:"ಎಲೆ ಫೋಟೋ ಆಯ್ಕೆ ಮಾಡಲು ಅಥವಾ ತೆಗೆಯಲು ಟ್ಯಾಪ್ ಮಾಡಿ (JPG / PNG / WebP, ಗರಿಷ್ಠ 5 MB)", cdBtn:"ಎಲೆಯನ್ನು ವಿಶ್ಲೇಷಿಸಿ", cdHist:"ನನ್ನ ಪತ್ತೆ ಇತಿಹಾಸ",
      mpTitle:"ನನ್ನ ಪತ್ತೆ ಇತಿಹಾಸ", mpNew:"+ ಹೊಸ ಎಲೆ ಪರೀಕ್ಷೆ", mpFilter:"ಫಿಲ್ಟರ್", mpReset:"ರೀಸೆಟ್", mpAll:"ಎಲ್ಲಾ ಬೆಳೆಗಳು",
      lgTitle:"ರೈತ ಸೈನ್ ಇನ್", lgSub:"ನೋಂದಾಯಿತ ಇಮೇಲ್ ಅಥವಾ ರೈತ ಐಡಿ (CS-XXXXXX) ಮೂಲಕ ಸೈನ್ ಇನ್ ಮಾಡಿ.", lgId:"ಇಮೇಲ್ ಅಥವಾ ರೈತ ಐಡಿ", lgPw:"ಪಾಸ್‌ವರ್ಡ್", lgBtn:"ಸೈನ್ ಇನ್",
      rgTitle:"ರೈತ ನೋಂದಣಿ", rgSub:"ನಿಮ್ಮ ಕ್ರಾಪ್‌ಸಾಥಿ ಖಾತೆ ರಚಿಸಿ. ಅಡ್ಮಿನ್ ಅನುಮೋದನೆಯ ನಂತರ ಲಾಗಿನ್ ಸಕ್ರಿಯವಾಗುತ್ತದೆ.", rgBtn:"ಪರಿಶೀಲನೆಗೆ ಸಲ್ಲಿಸಿ",
      fbTitle:"ರೈತ ಪ್ರತಿಕ್ರಿಯೆ ಮತ್ತು ನೆರವು", fbSub:"ಕ್ರಾಪ್‌ಸಾಥಿ ಬೆಂಬಲ ತಂಡಕ್ಕೆ ಪ್ರತಿಕ್ರಿಯೆ ಅಥವಾ ಸಹಾಯ ಸಂದೇಶ ಕಳುಹಿಸಿ.", fbBtn:"ಸಂದೇಶ ಕಳುಹಿಸಿ",
      rsTitle:"ಕೃಷಿ ಸಂಪನ್ಮೂಲಗಳು ಮತ್ತು ಮಾರುಕಟ್ಟೆ ಪೋರ್ಟಲ್‌ಗಳು", rsSub:"ಅಧಿಕೃತ ಮಂಡಿ ಬೆಲೆ ಪೋರ್ಟಲ್‌ಗಳು, ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು, ಸಹಾಯವಾಣಿ ಮತ್ತು ರೋಗ ಮಾರ್ಗದರ್ಶಿ."
    }
  };

  function getLang(){
    var saved = localStorage.getItem("cs_lang");
    if(saved && LANG_TEXT[saved]) return saved;
    return "en";
  }

  function t(key, fallback){
    var lang = getLang();
    var dict = LANG_TEXT[lang] || LANG_TEXT.en;
    if(Object.prototype.hasOwnProperty.call(dict, key)) return dict[key];
    if(Object.prototype.hasOwnProperty.call(LANG_TEXT.en, key)) return LANG_TEXT.en[key];
    return fallback || key;
  }

  function pickVoiceForLang(lang){
    if(!window.speechSynthesis || !speechSynthesis.getVoices) return null;
    var voices = speechSynthesis.getVoices() || [];
    if(!voices.length) return null;
    var bcp = (LANG_BCP[lang] || "en-IN").toLowerCase();
    var hints = LANG_VOICE_HINTS[lang] || [];
    var exact = voices.find(function(v){ return (v.lang || "").toLowerCase() === bcp; });
    if(exact) return exact;
    var prefix = voices.find(function(v){
      var vl = (v.lang || "").toLowerCase();
      return vl === lang || vl.indexOf(lang + "-") === 0 || vl.indexOf(lang + "_") === 0;
    });
    if(prefix) return prefix;
    var byName = voices.find(function(v){
      var vn = ((v.name || "") + " " + (v.lang || "")).toLowerCase();
      return hints.some(function(h){ return vn.indexOf(h) !== -1; });
    });
    return byName || null;
  }

  if(window.speechSynthesis && typeof speechSynthesis.addEventListener === "function"){
    speechSynthesis.addEventListener("voiceschanged", function(){
      speechSynthesis.getVoices();
    });
  }

  window.csSpeakText = function(txt, langOverride){
    if(!window.speechSynthesis || !txt) return false;
    var lang = (langOverride && LANG_BCP[langOverride]) ? langOverride : getLang();
    var bcp = LANG_BCP[lang] || "en-IN";
    speechSynthesis.cancel();
    var u = new SpeechSynthesisUtterance(String(txt));
    u.lang = bcp;
    var voice = pickVoiceForLang(lang);
    if(voice){
      u.voice = voice;
      u.lang = voice.lang || bcp;
    }
    speechSynthesis.speak(u);
    return true;
  };

  window.csGetLang = getLang;
  window.csGetBcp = function(lang){ return LANG_BCP[lang || getLang()] || "en-IN"; };
  window.csT = t;
  window.csLangText = LANG_TEXT;

  window.csApplyLanguage = function(lang){
    if(!LANG_TEXT[lang]) lang = "en";
    localStorage.setItem("cs_lang", lang);
    var dict = LANG_TEXT[lang];
    document.documentElement.lang = lang;

    document.querySelectorAll("[data-i]").forEach(function(el){
      var k = el.getAttribute("data-i");
      if(Object.prototype.hasOwnProperty.call(dict, k)){
        el.textContent = dict[k];
      }
    });

    document.querySelectorAll("[data-ph]").forEach(function(el){
      var k = el.getAttribute("data-ph");
      if(Object.prototype.hasOwnProperty.call(dict, k)){
        el.setAttribute("placeholder", dict[k]);
      }
    });

    document.querySelectorAll("#aiChips button[data-i]").forEach(function(btn){
      var k = btn.getAttribute("data-i");
      if(Object.prototype.hasOwnProperty.call(dict, k)){
        btn.dataset.q = dict[k];
      }
    });

    var hdrSel = document.getElementById("hdrLangSel");
    if(hdrSel && hdrSel.value !== lang) hdrSel.value = lang;
    var modalSel = document.getElementById("csLangSel");
    if(modalSel && modalSel.value !== lang) modalSel.value = lang;
    var cbSel = document.getElementById("cbLangSel");
    if(cbSel && cbSel.value !== lang) cbSel.value = lang;

    if(window.speechSynthesis) speechSynthesis.cancel();

    document.dispatchEvent(new CustomEvent("cs:languagechange", {
      detail: { lang: lang, bcp: LANG_BCP[lang] || "en-IN" }
    }));
  };
})();

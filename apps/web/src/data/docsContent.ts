/**
 * Default text of the live /docs page, in Bangla and English (Constitution: every user-facing string in both).
 * Admins can replace any section's text at /docs/admin; numbers that change come from the API, not from here.
 * Facts are sourced (PMIDs in the text) or measured (evals/RESULTS.md); simulated results are labelled as such.
 */

export type DocLang = "en" | "bn";
export type Part = "pitch" | "tech";
type T = { en: string; bn: string };

export interface DocSection {
  id: string;
  part: Part;
  title: T;
  lead: T;
  points: { en: string[]; bn: string[] };
}

const s = (id: string, part: Part, title: T, lead: T, en: string[], bn: string[]): DocSection => ({
  id,
  part,
  title,
  lead,
  points: { en, bn },
});

export const SECTIONS: DocSection[] = [
  // ------------------------------------------------------------ pitch deck
  s(
    "problem",
    "pitch",
    { en: "Problem", bn: "সমস্যা" },
    {
      en: "Inflammatory bowel disease (Crohn's disease and ulcerative colitis) is rising fast in South Asia, yet most people in Bangladesh have never heard of it.",
      bn: "প্রদাহজনিত অন্ত্রের রোগ (ক্রোনস ডিজিজ ও আলসারেটিভ কোলাইটিস) দক্ষিণ এশিয়ায় দ্রুত বাড়ছে, অথচ বাংলাদেশের বেশির ভাগ মানুষ এর নামই শোনেননি।",
    },
    [
      "6.8 million people lived with IBD worldwide in 2017 (GBD 2017, PMID 31648971).",
      "IBD is rising at an alarming rate in South Asia, and data from the region is scarce (Shenoy et al. 2025, PMID 39954693).",
      "Across 38 centres in our region, one in five Crohn's patients was given TB treatment, and diagnosis took a median of 12 months (Banerjee et al. 2022, PMID 35178742).",
      "There is no cure and no known cause, and food triggers differ from person to person, so no general diet can tell a patient what their own gut can take.",
    ],
    [
      "২০১৭ সালে বিশ্বে ৬৮ লাখ মানুষ আইবিডি নিয়ে বেঁচে ছিলেন (GBD 2017, PMID 31648971)।",
      "দক্ষিণ এশিয়ায় আইবিডি উদ্বেগজনক হারে বাড়ছে, আর এই অঞ্চলের তথ্য খুবই কম (Shenoy ও অন্যান্য ২০২৫, PMID 39954693)।",
      "আমাদের অঞ্চলের ৩৮টি কেন্দ্রে প্রতি পাঁচজন ক্রোনস রোগীর একজনকে যক্ষ্মার চিকিৎসা দেওয়া হয়েছিল, আর রোগ নির্ণয়ে মাঝামাঝি ১২ মাস লেগেছিল (Banerjee ও অন্যান্য ২০২২, PMID 35178742)।",
      "এর কোনো নিরাময় নেই, কারণও জানা নেই, আর কোন খাবারে সমস্যা হয় তা একেকজনের একেক রকম; তাই কোনো সাধারণ ডায়েট বলে দিতে পারে না একজন রোগীর পেট কী সহ্য করবে।",
    ],
  ),
  s(
    "solution",
    "pitch",
    { en: "Solution", bn: "সমাধান" },
    {
      en: "HappyGut is a Bangla-first companion for people with Crohn's disease and ulcerative colitis that learns each patient's own triggers.",
      bn: "HappyGut ক্রোনস ডিজিজ ও আলসারেটিভ কোলাইটিসের রোগীদের জন্য বাংলায় তৈরি একটি সহায়ক, যা প্রত্যেক রোগীর নিজের সমস্যার খাবার ও অভ্যাস চিনতে শেখে।",
    },
    [
      "Snap or type a meal in Bangla or English and get a verdict for each dish: likely OK, caution, likely trigger or not sure, with the reason, the published evidence and a gentler option.",
      "A two-minute nightly diary records foods, reactions, stools, sleep, stress and doses.",
      "The Flare Pattern Finder shows which foods and habits are linked to this person's worse days, always with counts and never as a proven cause.",
      "Remission and flare periods are tracked separately, an early outlook warns before risky days, and a one-page report goes to the doctor.",
      "Warning signs such as heavy bleeding stop all food advice and point to a doctor.",
    ],
    [
      "বাংলা বা ইংরেজিতে খাবারের ছবি তুলুন বা নাম লিখুন, প্রতিটি খাবারের মতামত পাবেন: সম্ভবত ঠিক আছে, সাবধান, সম্ভবত সমস্যা করবে বা নিশ্চিত নই; সঙ্গে কারণ, প্রকাশিত প্রমাণ আর হালকা একটি বিকল্প।",
      "রাতে দুই মিনিটের ডায়েরিতে খাবার, খাবারে কী হয়েছে, পায়খানা, ঘুম, মানসিক চাপ আর ওষুধ লেখা হয়।",
      "প্যাটার্ন ফাইন্ডার দেখায় কোন খাবার ও অভ্যাস এই মানুষটির খারাপ দিনগুলোর সঙ্গে জড়িত, সবসময় সংখ্যা দিয়ে, কখনো প্রমাণিত কারণ হিসেবে নয়।",
      "রেমিশন ও ফ্লেয়ারের সময় আলাদা করে দেখা যায়, ঝুঁকির দিনের আগে আগাম সতর্কতা আসে, আর চিকিৎসকের জন্য এক পাতার রিপোর্ট তৈরি হয়।",
      "বেশি রক্তপাতের মতো বিপদ সংকেত থাকলে খাবারের সব পরামর্শ থেমে যায় এবং ডাক্তারের কাছে যেতে বলা হয়।",
    ],
  ),
  s(
    "why_now",
    "pitch",
    { en: "Why now", bn: "কেন এখন" },
    { en: "Three things changed at once.", bn: "একসঙ্গে তিনটি জিনিস বদলেছে।" },
    [
      "Free-tier multimodal AI can now read a photo of a Bangladeshi plate and Bangla text at no cost per check.",
      "IBD is rising in newly industrialised countries, including ours (Ng et al. 2017, PMID 29050646), while regional data stays scarce.",
      "Keeping the decision in a tested, deterministic engine makes AI safe enough for everyday health self-management: the model reads and explains, it never decides.",
    ],
    [
      "বিনামূল্যের মাল্টিমোডাল এআই এখন কোনো খরচ ছাড়াই বাংলাদেশি খাবারের প্লেটের ছবি আর বাংলা লেখা পড়তে পারে।",
      "নতুন শিল্পোন্নত দেশগুলোতে, আমাদের দেশসহ, আইবিডি বাড়ছে (Ng ও অন্যান্য ২০১৭, PMID 29050646), অথচ এই অঞ্চলের তথ্য এখনো কম।",
      "সিদ্ধান্তটা একটি পরীক্ষিত, নির্দিষ্ট নিয়মের ইঞ্জিনে রাখলে প্রতিদিনের স্বাস্থ্য-যত্নে এআই ব্যবহার নিরাপদ হয়: মডেল পড়ে ও ব্যাখ্যা করে, কখনো সিদ্ধান্ত নেয় না।",
    ],
  ),
  s(
    "demo",
    "pitch",
    { en: "Product demo", bn: "প্রোডাক্ট ডেমো" },
    {
      en: "The app is live. Sign in with a test account (each holds sample records, not real patients) and follow the path below.",
      bn: "অ্যাপটি চালু আছে। একটি পরীক্ষামূলক অ্যাকাউন্ট দিয়ে ঢুকুন (প্রতিটিতে নমুনা তথ্য আছে, আসল রোগীর নয়) এবং নিচের ধাপগুলো দেখুন।",
    },
    [
      "Check a meal: type \"kacchi biryani, borhani, firni\" or take a photo.",
      "Open \"Why? See the evidence\" on a dish, then add the meal to the diary.",
      "Fill in tonight's diary, then open My patterns, My Gut and the doctor's report.",
      "Turn on \"stricture\" in Settings → Health profile and check the same meal again to see the verdicts change.",
      "Open Ask HappyGut and ask \"why was yesterday worse?\" in Bangla or English; open \"How this answer was made\" to see the models, tokens and sources.",
      "Read /about/ai for how the AI works, its measured limits and the data rules.",
    ],
    [
      "খাবার যাচাই করুন: \"কাচ্চি বিরিয়ানি, বোরহানি, ফিরনি\" লিখুন বা ছবি তুলুন।",
      "কোনো খাবারে \"কেন? প্রমাণ দেখুন\" খুলুন, তারপর খাবারটি ডায়েরিতে যোগ করুন।",
      "আজ রাতের ডায়েরি পূরণ করুন, তারপর আমার প্যাটার্ন, আমার পেট আর চিকিৎসকের রিপোর্ট দেখুন।",
      "সেটিংস → স্বাস্থ্য প্রোফাইলে \"স্ট্রিকচার\" চালু করে একই খাবার আবার যাচাই করুন, মতামত কীভাবে বদলায় দেখবেন।",
      "Ask HappyGut খুলে বাংলা বা ইংরেজিতে জিজ্ঞেস করুন \"গতকাল কেন খারাপ গেল?\"; মডেল, টোকেন ও সূত্র দেখতে \"এই উত্তর কীভাবে তৈরি হলো\" খুলুন।",
      "এআই কীভাবে কাজ করে, তার মাপা সীমা আর তথ্যের নিয়ম জানতে /about/ai পড়ুন।",
    ],
  ),
  s(
    "market",
    "pitch",
    { en: "Market opportunity", bn: "বাজারের সুযোগ" },
    {
      en: "We start where the need is least served and the data is most missing: Bangladesh.",
      bn: "আমরা শুরু করছি যেখানে প্রয়োজন সবচেয়ে কম মেটানো হয় আর তথ্য সবচেয়ে কম: বাংলাদেশে।",
    },
    [
      "Beachhead: people with IBD in Bangladesh and the Bangla-speaking diaspora, plus the caregivers who cook for them and their gastroenterologists.",
      "Next: South Asia, where IBD is rising fastest; then the 6.8 million people with IBD worldwide.",
      "Expansion is mostly data, not code: a new cuisine or language is a new set of dish and text files.",
      "There is no reliable count yet of people with IBD in Bangladesh; studies here are few (Ghosh et al. 2023, PMID 37283595), which is part of the problem we address.",
    ],
    [
      "শুরুর বাজার: বাংলাদেশের আইবিডি রোগী ও প্রবাসী বাংলাভাষী রোগী, তাঁদের জন্য যাঁরা রান্না করেন এবং তাঁদের গ্যাস্ট্রোএন্টারোলজিস্ট।",
      "এরপর: দক্ষিণ এশিয়া, যেখানে আইবিডি সবচেয়ে দ্রুত বাড়ছে; তারপর বিশ্বের ৬৮ লাখ আইবিডি রোগী।",
      "বিস্তার মূলত তথ্যের কাজ, কোডের নয়: নতুন রান্না বা ভাষা মানে খাবার ও লেখার নতুন কিছু ফাইল।",
      "বাংলাদেশে আইবিডি রোগী কতজন, তার নির্ভরযোগ্য হিসাব এখনো নেই; এখানে গবেষণা খুব কম (Ghosh ও অন্যান্য ২০২৩, PMID 37283595), আর এটাই আমাদের সমস্যার একটি অংশ।",
    ],
  ),
  s(
    "business_model",
    "pitch",
    { en: "Business model", bn: "ব্যবসার মডেল" },
    { en: "Planned revenue streams, clinic licence first:", bn: "পরিকল্পিত আয়ের পথ, প্রথমে ক্লিনিক লাইসেন্স:" },
    [
      "Clinic licence (primary): hospitals and GI clinics get pre-visit reports and remote follow-up for their IBD patients.",
      "Freemium for patients: free checks with limits; premium for unlimited checks, insights and meal ideas, priced for Bangladesh.",
      "Patient-support programmes: advice-free medicine and test reminders, a well-established paid category.",
      "Research insights: consented, anonymised, aggregate statistics only, once real patients choose to share.",
    ],
    [
      "ক্লিনিক লাইসেন্স (প্রধান): হাসপাতাল ও জিআই ক্লিনিক তাদের আইবিডি রোগীদের জন্য সাক্ষাতের আগের রিপোর্ট ও দূর থেকে খোঁজ রাখার সুবিধা পায়।",
      "রোগীদের জন্য ফ্রিমিয়াম: সীমিত যাচাই বিনামূল্যে; সীমাহীন যাচাই, বিশ্লেষণ ও খাবারের আইডিয়ার জন্য প্রিমিয়াম, বাংলাদেশের উপযোগী দামে।",
      "রোগী-সহায়তা কর্মসূচি: পরামর্শ ছাড়া শুধু ওষুধ ও পরীক্ষার রিমাইন্ডার, যা একটি প্রতিষ্ঠিত অর্থ-প্রদেয় ক্ষেত্র।",
      "গবেষণার তথ্য: শুধু সম্মতি নিয়ে, নাম-পরিচয় বাদ দিয়ে, সামষ্টিক পরিসংখ্যান; আসল রোগীরা শেয়ার করতে চাইলে তবেই।",
    ],
  ),
  s(
    "traction",
    "pitch",
    { en: "Traction", bn: "অগ্রগতি" },
    {
      en: "A working prototype with measured results. No real patients yet: the results below come from simulated patients and team-written test sets.",
      bn: "মাপা ফলাফলসহ একটি চালু প্রোটোটাইপ। এখনো কোনো আসল রোগী নেই: নিচের ফলাফল কৃত্রিম রোগী ও দলের লেখা পরীক্ষার সেট থেকে।",
    },
    [
      "Built step by step since 22 October; every pull request passes automated tests before it merges.",
      "The live counts below are what the running server holds right now (sample accounts plus anything judges add).",
    ],
    [
      "২২ অক্টোবর থেকে ধাপে ধাপে তৈরি; প্রতিটি পুল রিকোয়েস্ট স্বয়ংক্রিয় পরীক্ষা পার হয়ে তবেই যুক্ত হয়।",
      "নিচের লাইভ সংখ্যাগুলো এই মুহূর্তে চালু সার্ভারে যা আছে তা (নমুনা অ্যাকাউন্ট আর বিচারকেরা যা যোগ করেছেন)।",
    ],
  ),
  s(
    "competition",
    "pitch",
    { en: "Competition", bn: "প্রতিযোগিতা" },
    { en: "What patients use today, and what is missing:", bn: "রোগীরা আজ কী ব্যবহার করেন, আর কী নেই:" },
    [
      "Symptom trackers record what happened, but don't judge a meal before it's eaten.",
      "Generic and low-FODMAP diet apps give one list for everyone and don't know Bangladeshi dishes.",
      "General AI chatbots can answer differently each time, don't learn from a personal diary, and don't stop when a warning sign appears.",
      "Doctors' advice is personal but brief and infrequent; patients decide alone at every meal.",
    ],
    [
      "উপসর্গ লেখার অ্যাপ কী হয়েছে তা লিখে রাখে, কিন্তু খাওয়ার আগে খাবার নিয়ে মতামত দেয় না।",
      "সাধারণ ও লো-ফডম্যাপ ডায়েট অ্যাপ সবার জন্য একই তালিকা দেয় এবং বাংলাদেশি খাবার চেনে না।",
      "সাধারণ এআই চ্যাটবট একেকবার একেক উত্তর দিতে পারে, ব্যক্তিগত ডায়েরি থেকে শেখে না, আর বিপদ সংকেত দেখলেও থামে না।",
      "ডাক্তারের পরামর্শ ব্যক্তিগত, কিন্তু সংক্ষিপ্ত ও মাঝে মাঝে; প্রতিটি খাবারে রোগীকে একাই সিদ্ধান্ত নিতে হয়।",
    ],
  ),
  s(
    "advantage",
    "pitch",
    { en: "Unique advantage", bn: "আমাদের বিশেষত্ব" },
    { en: "Why this is hard to copy:", bn: "কেন এটি নকল করা কঠিন:" },
    [
      "A food knowledge graph of 109 dishes eaten in Bangladesh, with Bangla, English and English-letter names, linked to 25 Rule Cards that quote published IBD research.",
      "A deterministic, unit-tested verdict engine: the same meal always gets the same answer, and every warning cites its rule.",
      "Personal N-of-1 learning: each patient's own diary decides what is linked to their worse days.",
      "Safety and privacy built in: red flags first, personal details removed before any cloud AI call, photos never stored.",
      "Runs at $0 on free tiers, which matters for patients and clinics in Bangladesh.",
    ],
    [
      "বাংলাদেশে খাওয়া ১০৯টি খাবারের জ্ঞানভান্ডার, বাংলা, ইংরেজি ও ইংরেজি অক্ষরে নামসহ, যা প্রকাশিত আইবিডি গবেষণার বাক্য উদ্ধৃত করা ২৫টি নিয়ম-কার্ডের সঙ্গে যুক্ত।",
      "নির্দিষ্ট নিয়মের, পরীক্ষিত মতামত-ইঞ্জিন: একই খাবারে সবসময় একই উত্তর, আর প্রতিটি সতর্কতার পেছনে একটি নিয়মের সূত্র।",
      "ব্যক্তিগত শেখা: প্রত্যেক রোগীর নিজের ডায়েরিই ঠিক করে কোন জিনিস তাঁর খারাপ দিনের সঙ্গে জড়িত।",
      "নিরাপত্তা ও গোপনীয়তা শুরু থেকেই: আগে বিপদ সংকেত দেখা, যেকোনো ক্লাউড এআই-এর আগে ব্যক্তিগত তথ্য মুছে ফেলা, ছবি কখনো রাখা হয় না।",
      "বিনামূল্যের সেবায় শূন্য খরচে চলে, যা বাংলাদেশের রোগী ও ক্লিনিকের জন্য জরুরি।",
    ],
  ),
  s(
    "go_to_market",
    "pitch",
    { en: "Go-to-market", bn: "বাজারে পৌঁছানোর পরিকল্পনা" },
    { en: "Clinic first, then patients directly:", bn: "প্রথমে ক্লিনিক, তারপর সরাসরি রোগী:" },
    [
      "Pilot with gastroenterology clinics in Dhaka: doctors invite their IBD patients and receive the pre-visit report.",
      "Pilot measures: 4-week diary retention, symptom-free days and food-related quality of life (FR-QoL-29).",
      "Grow through patient communities and Bangla awareness content about Crohn's and colitis.",
      "Then the Bangla-speaking diaspora and the wider South Asian region.",
    ],
    [
      "ঢাকার গ্যাস্ট্রোএন্টারোলজি ক্লিনিকের সঙ্গে পাইলট: ডাক্তাররা তাঁদের আইবিডি রোগীদের আমন্ত্রণ জানাবেন এবং সাক্ষাতের আগের রিপোর্ট পাবেন।",
      "পাইলটে যা মাপা হবে: ৪ সপ্তাহ ডায়েরি চালিয়ে যাওয়া, উপসর্গহীন দিন এবং খাবার-সম্পর্কিত জীবনের মান (FR-QoL-29)।",
      "রোগীদের কমিউনিটি এবং ক্রোনস ও কোলাইটিস নিয়ে বাংলায় সচেতনতামূলক লেখার মাধ্যমে বাড়ানো।",
      "এরপর প্রবাসী বাংলাভাষী এবং দক্ষিণ এশিয়ার বৃহত্তর অঞ্চল।",
    ],
  ),
  s(
    "team",
    "pitch",
    { en: "Team", bn: "দল" },
    {
      en: "The people building HappyGut. Five members in Bangladesh and Sakib Zubair, our NRB (non-resident Bangladeshi) member in Canada; each card shows the roles we declared in the portal.",
      bn: "যাঁরা HappyGut তৈরি করছেন। বাংলাদেশে পাঁচজন, আর কানাডা থেকে আমাদের প্রবাসী বাংলাদেশি (NRB) সদস্য সাকিব জুবায়ের; প্রত্যেকের কার্ডে পোর্টালে ঘোষিত ভূমিকাগুলো দেখানো হয়েছে।",
    },
    [],
    [],
  ),
  s(
    "vision",
    "pitch",
    { en: "Vision", bn: "আমাদের লক্ষ্য" },
    {
      en: "From Bangladesh to the world: help every person with IBD know their own gut, and help research finally see South Asian patients.",
      bn: "বাংলাদেশ থেকে বিশ্বে: আইবিডিতে আক্রান্ত প্রত্যেক মানুষ যেন নিজের পেটকে জানতে পারেন, আর গবেষণা যেন অবশেষে দক্ষিণ এশিয়ার রোগীদের দেখতে পায়।",
    },
    [
      "If thousands of patients choose to share anonymised patterns, machine learning could show researchers what no single clinic can see.",
      "Awareness: more people in Bangladesh should know what Crohn's disease and colitis are, so diagnosis comes sooner.",
      "Bangladesh could help answer a global question about why IBD happens and what triggers it.",
    ],
    [
      "হাজারো রোগী যদি নাম-পরিচয় ছাড়া তাঁদের প্যাটার্ন শেয়ার করতে চান, মেশিন লার্নিং গবেষকদের এমন কিছু দেখাতে পারে যা কোনো একক ক্লিনিক দেখতে পায় না।",
      "সচেতনতা: বাংলাদেশে আরও মানুষ জানুক ক্রোনস ডিজিজ ও কোলাইটিস কী, যাতে রোগ তাড়াতাড়ি ধরা পড়ে।",
      "আইবিডি কেন হয় আর কিসে বাড়ে, এই বৈশ্বিক প্রশ্নের উত্তরে বাংলাদেশ অবদান রাখতে পারে।",
    ],
  ),

  // ------------------------------------------------------------ technical documentation
  s(
    "overview",
    "tech",
    { en: "Product overview", bn: "প্রোডাক্টের পরিচিতি" },
    {
      en: "What HappyGut does, for whom, and the core use cases.",
      bn: "HappyGut কী করে, কাদের জন্য, আর প্রধান ব্যবহারগুলো।",
    },
    [
      "Users: adults with Crohn's disease or ulcerative colitis (Bangla-first, mobile); the caregivers who cook; their gastroenterologists, through the report.",
      "Use case 1: before eating, check a meal and get a personal, cited verdict per dish.",
      "Use case 2: each night, a two-minute diary; over weeks, see what is linked to worse days.",
      "Use case 3: track remission and flare periods, weight, medicines and tests; take a one-page report to the doctor.",
      "Use case 4: ask HappyGut a question in Bangla or English (\"why was yesterday worse?\", \"what do papers say about lactose?\"); a tool-using assistant answers from the person's own records and cited papers, never about medicines.",
      "Transparency: every answer shows how it was made (models, fallbacks, tokens, sources), and /about/ai explains the AI, its limits and the data rules.",
      "Not a medical device: it never diagnoses, never says a food is \"safe\" and never gives medicine advice.",
    ],
    [
      "ব্যবহারকারী: ক্রোনস ডিজিজ বা আলসারেটিভ কোলাইটিসে আক্রান্ত প্রাপ্তবয়স্ক (প্রথমে বাংলা, মোবাইলে); যাঁরা রান্না করেন; আর রিপোর্টের মাধ্যমে তাঁদের গ্যাস্ট্রোএন্টারোলজিস্ট।",
      "ব্যবহার ১: খাওয়ার আগে খাবার যাচাই করে প্রতিটি খাবারের ব্যক্তিগত, সূত্রসহ মতামত।",
      "ব্যবহার ২: প্রতি রাতে দুই মিনিটের ডায়েরি; কয়েক সপ্তাহে দেখা যায় কোন জিনিস খারাপ দিনের সঙ্গে জড়িত।",
      "ব্যবহার ৩: রেমিশন ও ফ্লেয়ারের সময়, ওজন, ওষুধ ও পরীক্ষার হিসাব; ডাক্তারের কাছে এক পাতার রিপোর্ট।",
      "ব্যবহার ৪: বাংলা বা ইংরেজিতে HappyGut-কে প্রশ্ন করুন (\"গতকাল কেন খারাপ গেল?\", \"ল্যাকটোজ নিয়ে গবেষণা কী বলে?\"); টুল-ব্যবহারকারী একটি সহায়ক মানুষটির নিজের রেকর্ড ও সূত্রসহ গবেষণাপত্র থেকে উত্তর দেয়, ওষুধ নিয়ে কখনো নয়।",
      "স্বচ্ছতা: প্রতিটি উত্তর দেখায় সেটি কীভাবে তৈরি হলো (মডেল, বিকল্প, টোকেন, সূত্র), আর /about/ai এআই, তার সীমা ও তথ্যের নিয়ম ব্যাখ্যা করে।",
      "এটি চিকিৎসা যন্ত্র নয়: রোগ নির্ণয় করে না, কোনো খাবারকে \"নিরাপদ\" বলে না এবং ওষুধ নিয়ে পরামর্শ দেয় না।",
    ],
  ),
  s(
    "features",
    "tech",
    { en: "Feature matrix", bn: "ফিচারের তালিকা" },
    {
      en: "Status read from the running server: \"live\" means it works right now on this deployment.",
      bn: "অবস্থা চালু সার্ভার থেকে পড়া: \"চালু\" মানে এই মুহূর্তে এই সার্ভারে কাজ করছে।",
    },
    [],
    [],
  ),
  s(
    "architecture",
    "tech",
    { en: "Architecture", bn: "কাঠামো" },
    {
      en: "UI → API → services → data. The decision stays in the deterministic engine; models only read and explain.",
      bn: "ইন্টারফেস → এপিআই → সার্ভিস → তথ্য। সিদ্ধান্ত থাকে নির্দিষ্ট নিয়মের ইঞ্জিনে; মডেল শুধু পড়ে আর ব্যাখ্যা করে।",
    },
    [
      "Web app: React PWA on Vercel, Bangla and English, installable on a phone.",
      "API: FastAPI on Render; the meal check is a LangGraph flow streamed to the phone over Server-Sent Events; a model router picks the model for each task.",
      "Ask HappyGut: a planner model picks one of 6 read-only tools (day, patterns, food, papers, overview, food test), a writer words the answer from the tool's facts, and a check sends a weak answer to a stronger model or a template.",
      "Paper search: 842 passages from 30 CC BY papers, searched locally with BM25 + embeddings (contextual hybrid RAG).",
      "Knowledge: 109 dishes and 25 Rule Cards as reviewed YAML files, loaded into an in-memory graph.",
      "Storage: every record (profile, meal checks, diary, periods, weight, medicines, doses, appointments) lives in Supabase Postgres through SQLAlchemy in the live app, with row-level security on each table, so what you enter is kept across restarts; the same contract tests pass on Postgres and on the in-memory store used for local runs. The food knowledge graph is also in Neo4j AuraDB for AI tools, with the same answers as the seeds (0 mismatches).",
      "Around it: n8n for scheduled jobs, Langfuse for traces, and four read-only MCP servers for AI clients.",
    ],
    [
      "ওয়েব অ্যাপ: Vercel-এ React PWA, বাংলা ও ইংরেজি, ফোনে ইনস্টল করা যায়।",
      "এপিআই: Render-এ FastAPI; খাবার যাচাই একটি LangGraph ধারা, যা Server-Sent Events দিয়ে ফোনে ধাপে ধাপে আসে; একটি মডেল রাউটার প্রতিটি কাজের জন্য মডেল বাছাই করে।",
      "Ask HappyGut: একটি পরিকল্পক মডেল ৬টি শুধু-পড়ার টুলের একটি বাছাই করে (দিন, প্যাটার্ন, খাবার, গবেষণাপত্র, সারসংক্ষেপ, খাবার-পরীক্ষা), একটি লেখক মডেল টুলের তথ্য থেকে উত্তর লেখে, আর একটি যাচাই দুর্বল উত্তর শক্তিশালী মডেল বা নির্দিষ্ট ছকে পাঠায়।",
      "গবেষণাপত্র খোঁজা: ৩০টি CC BY গবেষণাপত্রের ৮৪২টি অংশ, এই সার্ভারেই BM25 + এমবেডিং দিয়ে খোঁজা (কনটেক্সচুয়াল হাইব্রিড RAG)।",
      "জ্ঞানভান্ডার: যাচাই করা YAML ফাইলে ১০৯টি খাবার ও ২৫টি নিয়ম-কার্ড, মেমরিতে একটি গ্রাফে লোড হয়।",
      "সংরক্ষণ: প্রতিটি রেকর্ড (প্রোফাইল, খাবার যাচাই, ডায়েরি, পর্ব, ওজন, ওষুধ, ডোজ, অ্যাপয়েন্টমেন্ট) লাইভ অ্যাপে SQLAlchemy দিয়ে Supabase Postgres-এ থাকে, প্রতিটি টেবিলে রো-লেভেল সিকিউরিটিসহ, তাই আপনার দেওয়া তথ্য রিস্টার্টের পরেও থাকে; Postgres আর লোকাল চালানোর মেমরি-স্টোর একই চুক্তি-পরীক্ষায় উত্তীর্ণ। খাবারের জ্ঞান-গ্রাফ এআই টুলের জন্য Neo4j AuraDB-তেও আছে, বীজ ফাইলের মতোই উত্তর দেয় (০টি অমিল)।",
      "চারপাশে: নির্ধারিত কাজের জন্য n8n, ট্রেসের জন্য Langfuse, আর এআই ক্লায়েন্টদের জন্য চারটি শুধু-পড়ার MCP সার্ভার।",
    ],
  ),
  s(
    "data_flow",
    "tech",
    { en: "Data flow", bn: "তথ্যের প্রবাহ" },
    {
      en: "Input → processing → AI → output → feedback, for one meal check and the diary loop.",
      bn: "ইনপুট → প্রক্রিয়া → এআই → ফলাফল → ফিডব্যাক, একটি খাবার যাচাই ও ডায়েরির চক্রে।",
    },
    [],
    [],
  ),
  s(
    "stack",
    "tech",
    { en: "Technology stack", bn: "প্রযুক্তি" },
    { en: "Open source wherever possible; free tiers with no card.", bn: "যেখানে সম্ভব ওপেন সোর্স; কার্ড ছাড়া বিনামূল্যের সেবা।" },
    [
      "Frontend: React 19, Vite, Tailwind CSS, TanStack Query, Zod, react-i18next, Recharts, installable PWA.",
      "Backend: Python 3.11, FastAPI, Pydantic v2, LangGraph, Pydantic-AI, Server-Sent Events.",
      "AI: Gemini Flash-Lite / Flash and gemini-embedding-001 (Google AI Studio free tier), gpt-oss-20b / 120b and Llama Prompt Guard 2 on Groq, a model router with fallbacks and escalation, BM25 + embedding retrieval, LightGBM with SHAP, Microsoft Presidio + spaCy.",
      "Data: YAML knowledge seeds, in-memory graph (also loaded into Neo4j AuraDB for the MCP server); Supabase Postgres through SQLAlchemy 2 for every record; offline Ollama jobs (Gemma 3 12B) and BGE-M3 embeddings.",
      "Infra and tools: Vercel, Render, n8n, Langfuse, MCP Python SDK, GitHub Actions, Playwright, Claude Code.",
    ],
    [
      "ফ্রন্টএন্ড: React 19, Vite, Tailwind CSS, TanStack Query, Zod, react-i18next, Recharts, ইনস্টলযোগ্য PWA।",
      "ব্যাকএন্ড: Python 3.11, FastAPI, Pydantic v2, LangGraph, Pydantic-AI, Server-Sent Events।",
      "এআই: Gemini Flash-Lite / Flash ও gemini-embedding-001 (Google AI Studio-র বিনামূল্যের স্তর), Groq-এ gpt-oss-20b / 120b ও Llama Prompt Guard 2, বিকল্প ও উন্নীতকরণসহ মডেল রাউটার, BM25 + এমবেডিং খোঁজ, SHAP-সহ LightGBM, Microsoft Presidio + spaCy।",
      "তথ্য: YAML জ্ঞানভান্ডার, মেমরিতে গ্রাফ (MCP সার্ভারের জন্য Neo4j AuraDB-তেও লোড করা); প্রতিটি রেকর্ডের জন্য SQLAlchemy 2 দিয়ে Supabase Postgres; অফলাইন Ollama কাজ (Gemma 3 12B) ও BGE-M3 এমবেডিং।",
      "ইনফ্রা ও টুল: Vercel, Render, n8n, Langfuse, MCP Python SDK, GitHub Actions, Playwright, Claude Code।",
    ],
  ),
  s(
    "api",
    "tech",
    { en: "API documentation", bn: "এপিআই ডকুমেন্টেশন" },
    {
      en: "Every endpoint below is read from the running API's own route table, so this list cannot drift from the code.",
      bn: "নিচের প্রতিটি এন্ডপয়েন্ট চালু এপিআই-এর নিজের রুট-তালিকা থেকে পড়া, তাই এই তালিকা কোডের সঙ্গে অমিল হতে পারে না।",
    },
    [
      "Patient endpoints need a sign-in token (signed, 12-hour expiry; repeated wrong passwords lock an email for 5 minutes).",
      "Job endpoints need the n8n bearer token; docs-admin endpoints need the admin token from /docs/admin.",
      "APIs we call: Gemini (reading, embeddings), Groq (explanations, assistant answers, prompt-attack screen), Langfuse (traces, optional); Europe PMC was used offline to confirm every quoted source.",
      "Your data: GET /v1/me/export downloads everything kept about the signed-in person; DELETE /v1/me/data deletes it.",
    ],
    [
      "রোগীর এন্ডপয়েন্টে সাইন-ইন টোকেন লাগে (স্বাক্ষরিত, ১২ ঘণ্টা মেয়াদ; বারবার ভুল পাসওয়ার্ডে ইমেইলটি ৫ মিনিট বন্ধ থাকে)।",
      "নির্ধারিত কাজের এন্ডপয়েন্টে n8n-এর টোকেন লাগে; ডকস-অ্যাডমিন এন্ডপয়েন্টে /docs/admin থেকে পাওয়া টোকেন লাগে।",
      "আমরা যেসব এপিআই ডাকি: Gemini (পড়া, এমবেডিং), Groq (ব্যাখ্যা, সহায়কের উত্তর, প্রম্পট-আক্রমণ যাচাই), Langfuse (ট্রেস, ঐচ্ছিক); প্রতিটি উদ্ধৃত সূত্র যাচাইয়ে অফলাইনে Europe PMC ব্যবহার করা হয়েছে।",
      "আপনার তথ্য: GET /v1/me/export সাইন-ইন করা মানুষটির রাখা সব তথ্য নামিয়ে দেয়; DELETE /v1/me/data তা মুছে ফেলে।",
    ],
  ),
  s(
    "data_layer",
    "tech",
    { en: "Data layer", bn: "তথ্যের স্তর" },
    { en: "Where data comes from, where it lives and how it is protected.", bn: "তথ্য কোথা থেকে আসে, কোথায় থাকে আর কীভাবে সুরক্ষিত থাকে।" },
    [
      "Sources: dishes written by the team; Rule Cards drafted from open-access IBD guidance, each paper confirmed by DOI / PMID and its exact sentence retrieved; every item reviewed by an LLM judge (not clinical review).",
      "No scraping: knowledge is authored from licensed sources, with each licence recorded.",
      "Paper corpus: 30 open-access IBD papers under CC BY, licence checked per paper, split into 842 passages with an AI-written context header each, for exact quotes in explanations and Ask HappyGut.",
      "Patient data: the prototype holds sample accounts only, labelled as sample data; evaluation uses a labelled simulated cohort.",
      "Privacy: personal details removed before any cloud AI call (Bangladesh rules + Presidio); photos checked, stripped of location data, read once and never stored.",
    ],
    [
      "উৎস: খাবারগুলো দলের লেখা; নিয়ম-কার্ড খোলা আইবিডি নির্দেশিকা থেকে খসড়া, প্রতিটি গবেষণাপত্র DOI / PMID দিয়ে নিশ্চিত ও তার হুবহু বাক্যসহ; প্রতিটি জিনিস একটি এলএলএম বিচারক যাচাই করেছে (চিকিৎসকের যাচাই নয়)।",
      "কোনো স্ক্র্যাপিং নেই: জ্ঞানভান্ডার লাইসেন্সপ্রাপ্ত উৎস থেকে লেখা, প্রতিটি লাইসেন্স লিখে রাখা।",
      "গবেষণাপত্রের সংগ্রহ: CC BY লাইসেন্সের ৩০টি খোলা আইবিডি গবেষণাপত্র, প্রতিটির লাইসেন্স যাচাই করা, ৮৪২টি অংশে ভাগ করা, প্রতিটিতে এআই-এর লেখা একটি প্রসঙ্গ-শিরোনাম; ব্যাখ্যা ও Ask HappyGut-এ হুবহু উদ্ধৃতির জন্য।",
      "রোগীর তথ্য: প্রোটোটাইপে শুধু নমুনা অ্যাকাউন্ট, নমুনা হিসেবে চিহ্নিত; মূল্যায়নে চিহ্নিত কৃত্রিম রোগীর দল ব্যবহার করা হয়।",
      "গোপনীয়তা: যেকোনো ক্লাউড এআই-এর আগে ব্যক্তিগত তথ্য মুছে ফেলা হয় (বাংলাদেশি নিয়ম + Presidio); ছবি যাচাই করে অবস্থানের তথ্য সরিয়ে একবার পড়া হয়, কখনো রাখা হয় না।",
    ],
  ),
  s(
    "ai_layer",
    "tech",
    { en: "AI layer", bn: "এআই স্তর" },
    { en: "Which models do what, and how results stay explainable.", bn: "কোন মডেল কী করে, আর ফলাফল কীভাবে ব্যাখ্যাযোগ্য থাকে।" },
    [
      "Perception: Gemini reads a photo or text into dishes as JSON; typed dish names are matched locally without a model call.",
      "A dish without a recipe: a model lists its usual ingredients, the person corrects the list, and the engine judges it from a reviewed table of 120 ingredients. With anything unknown, it is never \"Likely OK\".",
      "Graph retrieval: dish → ingredients → components → Rule Cards for this patient's diagnosis and state → the paper and its quoted sentence.",
      "Decision: a deterministic engine; stricture rules first; no evidence means \"not sure\".",
      "Explanation: gpt-oss-20b on Groq (Gemini and gpt-oss-120b as fallback and escalation) explains only the engine's verdict and the retrieved evidence, and may quote one paper sentence; a guard checks the text and falls back to a template.",
      "Ask HappyGut: a tool-using assistant (planner → one of 6 read-only tools → writer → check), answering from the person's own records and cited papers; medicine and danger-sign questions are answered by rules.",
      "Personalisation: the Bayesian Pattern Finder (≥ 3 exposures, \"linked to\", never \"caused\") and a LightGBM flare estimate with SHAP drivers, trained on simulated patients.",
    ],
    [
      "পড়া: Gemini ছবি বা লেখা থেকে খাবারগুলো JSON আকারে বের করে; লেখা খাবারের নাম মডেল ছাড়াই মেলানো হয়।",
      "রেসিপি নেই এমন খাবার: মডেল সাধারণ উপকরণের তালিকা দেয়, মানুষটি তা ঠিক করেন, আর ইঞ্জিন ১২০টি যাচাই করা উপকরণের ছক থেকে বিচার করে। কিছু অজানা থাকলে কখনো \"সম্ভবত ঠিক আছে\" বলে না।",
      "গ্রাফ থেকে খোঁজা: খাবার → উপকরণ → উপাদান → রোগীর রোগ ও অবস্থার নিয়ম-কার্ড → গবেষণাপত্র ও তার উদ্ধৃত বাক্য।",
      "সিদ্ধান্ত: নির্দিষ্ট নিয়মের ইঞ্জিন; আগে স্ট্রিকচারের নিয়ম; প্রমাণ না থাকলে \"নিশ্চিত নই\"।",
      "ব্যাখ্যা: Groq-এ gpt-oss-20b (বিকল্প ও উন্নীতকরণে Gemini ও gpt-oss-120b) শুধু ইঞ্জিনের মতামত আর পাওয়া প্রমাণ ব্যাখ্যা করে, গবেষণাপত্রের একটি বাক্য উদ্ধৃত করতে পারে; একটি যাচাই-ধাপ লেখাটি মিলিয়ে দেখে, না মিললে নির্দিষ্ট ছকের লেখা দেখায়।",
      "Ask HappyGut: টুল-ব্যবহারকারী একটি সহায়ক (পরিকল্পক → ৬টি শুধু-পড়ার টুলের একটি → লেখক → যাচাই), যা মানুষটির নিজের রেকর্ড ও সূত্রসহ গবেষণাপত্র থেকে উত্তর দেয়; ওষুধ ও বিপদ-সংকেতের প্রশ্নের উত্তর দেয় নিয়ম।",
      "ব্যক্তিগতকরণ: বেইজিয়ান প্যাটার্ন ফাইন্ডার (অন্তত ৩ বার, \"জড়িত\", কখনো \"কারণ\" নয়) আর SHAP কারণসহ LightGBM ফ্লেয়ার অনুমান, কৃত্রিম রোগীর তথ্যে শেখানো।",
    ],
  ),
  s(
    "llm_use",
    "tech",
    { en: "Use of LLMs: model routing", bn: "এলএলএম-এর ব্যবহার: মডেল রাউটিং" },
    {
      en: "A router gives each task its own model, chosen from our own benchmark (evals/ROUTER.md), with fallbacks when a model fails and a stronger model only when an answer fails a check. The table below is the live routing table of this server.",
      bn: "একটি রাউটার প্রতিটি কাজের জন্য আলাদা মডেল দেয়, যা আমাদের নিজেদের বেঞ্চমার্ক (evals/ROUTER.md) থেকে বাছাই করা; কোনো মডেল ব্যর্থ হলে বিকল্প মডেল, আর কোনো উত্তর যাচাইয়ে ফেল করলে তবেই শক্তিশালী মডেল। নিচের টেবিলটি এই সার্ভারের লাইভ রাউটিং টেবিল।",
    },
    [
      "Reading a typed meal: Gemini Flash-Lite (100% English, 97% Bangla in our benchmark); photos: Flash-Lite, then Flash.",
      "Writing explanations and assistant answers: gpt-oss-20b on Groq (passed our source check 12 of 12, against 1 of 12 for Flash-Lite); gpt-oss-120b or Gemini Flash rewrite an answer that fails a check.",
      "Llama Prompt Guard 2 (86M) screens typed meals for prompt attacks; gemini-embedding-001 embeds the paper passages.",
      "Every model choice, fallback and retry is shown in \"How this answer was made\", with the tokens used.",
      "Claude (via Claude Code) is used only to build the app and as the LLM judge for the knowledge review, never at runtime.",
    ],
    [
      "লেখা খাবার পড়া: Gemini Flash-Lite (আমাদের বেঞ্চমার্কে ইংরেজিতে ১০০%, বাংলায় ৯৭%); ছবি: আগে Flash-Lite, তারপর Flash।",
      "ব্যাখ্যা ও সহায়কের উত্তর লেখা: Groq-এ gpt-oss-20b (আমাদের সূত্র-যাচাইয়ে ১২টির মধ্যে ১২টি পাস, Flash-Lite-এর ১২টির মধ্যে ১টি); যাচাইয়ে ফেল করা উত্তর gpt-oss-120b বা Gemini Flash নতুন করে লেখে।",
      "Llama Prompt Guard 2 (86M) লেখা খাবারে প্রম্পট-আক্রমণ খোঁজে; gemini-embedding-001 গবেষণাপত্রের অংশগুলোর এমবেডিং তৈরি করে।",
      "প্রতিটি মডেল বাছাই, বিকল্প আর পুনরায় চেষ্টা \"এই উত্তর কীভাবে তৈরি হলো\"-তে দেখানো হয়, খরচ হওয়া টোকেনসহ।",
      "Claude (Claude Code-এর মাধ্যমে) শুধু অ্যাপ তৈরিতে আর জ্ঞানভান্ডার যাচাইয়ের এলএলএম বিচারক হিসেবে ব্যবহৃত, অ্যাপ চলার সময় কখনো নয়।",
    ],
  ),
  s(
    "rag",
    "tech",
    { en: "RAG: contextual hybrid retrieval over papers", bn: "RAG: গবেষণাপত্রে কনটেক্সচুয়াল হাইব্রিড খোঁজ" },
    {
      en: "Explanations and Ask HappyGut can quote one exact sentence from a licensed IBD paper. Retrieval runs locally on this server; the query embeddings for app questions are computed offline.",
      bn: "ব্যাখ্যা ও Ask HappyGut লাইসেন্সপ্রাপ্ত আইবিডি গবেষণাপত্র থেকে হুবহু একটি বাক্য উদ্ধৃত করতে পারে। খোঁজ এই সার্ভারেই চলে; অ্যাপের প্রশ্নগুলোর এমবেডিং আগে থেকেই অফলাইনে হিসাব করা।",
    },
    [
      "Corpus: 30 CC BY papers, licence checked per paper; split into 842 passages by section-aware, variable-length chunking (120–320 words, never across a section).",
      "Contextual retrieval: an LLM-written header for every passage, embedded with it. With headers, embedding search finds an answer for 89% of app questions (75% without).",
      "Hybrid search: BM25 keywords + embeddings, fused with reciprocal rank fusion (82% on the same questions; keywords alone 73%).",
      "Knowledge-graph retrieval: dish → ingredients → components → the Rule Cards for this diagnosis and state, each with its DOI / PMID and exact sentence.",
      "Graph-guided search, measured and kept off: walking component → Rule Card → cited paper → passage and fusing it with the search found every Bangla question (6 of 6, against 5 of 6) and ranked the first good passage higher, but found 2 fewer of the 56 app questions (79% against 82%), and the quote shown was as good (31 against 30 state a finding or advice). No clear gain, so the app keeps the current search.",
      "Faithfulness (our own Ragas-style check): 94% of answer sentences supported when papers are given, 88% without. A sentence that points back (\"This…\") is never quoted.",
      "Not used in the live app: a vector database or a reranker (the corpus is small and indexed in memory, about 2 ms per search).",
    ],
    [
      "সংগ্রহ: ৩০টি CC BY গবেষণাপত্র, প্রতিটির লাইসেন্স যাচাই করা; অংশ-বুঝে, ভিন্ন দৈর্ঘ্যে ভাগ করে ৮৪২টি অংশ (১২০–৩২০ শব্দ, কখনো এক অংশ পেরিয়ে নয়)।",
      "কনটেক্সচুয়াল খোঁজ: প্রতিটি অংশের জন্য এলএলএম-এর লেখা একটি শিরোনাম, অংশের সঙ্গে এমবেড করা। শিরোনামসহ এমবেডিং খোঁজ অ্যাপের ৮৯% প্রশ্নের উত্তর খুঁজে পায় (শিরোনাম ছাড়া ৭৫%)।",
      "হাইব্রিড খোঁজ: BM25 কিওয়ার্ড + এমবেডিং, রেসিপ্রোকাল র‍্যাঙ্ক ফিউশনে মেলানো (একই প্রশ্নে ৮২%; শুধু কিওয়ার্ডে ৭৩%)।",
      "জ্ঞান-গ্রাফ থেকে খোঁজ: খাবার → উপকরণ → উপাদান → এই রোগ ও অবস্থার নিয়ম-কার্ড, প্রতিটির DOI / PMID ও হুবহু বাক্যসহ।",
      "গ্রাফ-নির্দেশিত খোঁজ, মাপা হয়েছে কিন্তু চালু নয়: উপাদান → নিয়ম-কার্ড → উদ্ধৃত গবেষণাপত্র → অনুচ্ছেদ ধরে হেঁটে খোঁজের সঙ্গে মেলালে বাংলার সব প্রশ্নে উত্তর মেলে (৬টির ৬টি, আগে ৫টি) আর প্রথম ভালো অনুচ্ছেদ আগে আসে, কিন্তু অ্যাপের ৫৬টি প্রশ্নের ২টি কম পায় (৭৯%, আগে ৮২%), আর দেখানো উদ্ধৃতি একই মানের (৩১টি বনাম ৩০টিতে ফলাফল বা পরামর্শ)। স্পষ্ট লাভ নেই, তাই অ্যাপ আগের খোঁজই রাখে।",
      "বিশ্বস্ততা (আমাদের নিজের Ragas-ধাঁচের যাচাই): গবেষণাপত্র দিলে উত্তরের ৯৪% বাক্য সমর্থিত, না দিলে ৮৮%। আগের কথা নির্দেশ করে এমন বাক্য (\"এটি…\") কখনো উদ্ধৃত হয় না।",
      "লাইভ অ্যাপে ব্যবহার হয় না: ভেক্টর ডেটাবেস বা রির‍্যাঙ্কার (সংগ্রহ ছোট, মেমরিতে সূচিবদ্ধ, প্রতি খোঁজে প্রায় ২ মিলিসেকেন্ড)।",
    ],
  ),
  s(
    "ai_eval",
    "tech",
    { en: "AI evaluation", bn: "এআই মূল্যায়ন" },
    {
      en: "We measure before we claim. Every number on this page comes from a report in evals/ with the command that reproduces it, and an evaluation gate runs on every push.",
      bn: "দাবি করার আগে আমরা মাপি। এই পাতার প্রতিটি সংখ্যা evals/-এর কোনো রিপোর্ট থেকে, যেটি আবার চালানোর কমান্ডসহ আছে; আর প্রতিটি পুশে একটি মূল্যায়ন-গেট চলে।",
    },
    [
      "CI evaluation gate: 7 checks with pass marks on every push (red-flag suite, safety rules, output guard, engine, dish names, retrieval, Pattern Finder); a drop fails the build. It found 3 real safety gaps on its first run.",
      "The gate is tested to fail: CI weakens one layer at a time (red flags stop seeing heavy bleeding, the medicine rule is switched off, the guard forgets \"safe\", search returns nothing) and checks that the gate turns red each time.",
      "Prompt-version gate: every runtime prompt is pinned by its SHA-256, so a released prompt can't be edited in place; a new version can't merge until its evaluation is recorded at its pass mark (evals/prompts.json) and its safety rules are still stated. 23 of 23 checks pass on 6 prompts.",
      "Retrieval ablation: keyword / embedding / hybrid, with and without context headers, on 56 app questions plus free Bangla and English questions.",
      "LLM-as-judge checked by a second judge from another model family: Cohen's κ 0.48–0.51 (moderate agreement), so the grades are reported as rough.",
      "Model router benchmark (60 typed meals, 12 explanations, several models) and an assistant evaluation (right tool 24 of 24; safety questions 4 of 4 with no model).",
      "Simulated-patient evaluations: Pattern Finder with realistic diary mistakes, a 3-day food test on held-out patients, and the flare-risk model (ROC AUC 0.658 vs 0.558).",
      "Human review: a blind sheet of 30 judge-graded passages and 28 assistant answers, with a rubric and Cohen's κ against the LLM judge, is ready (evals/HUMAN_REVIEW.md). No human grades are recorded yet, so it claims nothing.",
      "Limits: test sets are ours, patient data is simulated, and no clinician has graded answers yet.",
    ],
    [
      "CI মূল্যায়ন-গেট: প্রতিটি পুশে পাস-নম্বরসহ ৭টি যাচাই (বিপদ সংকেতের সেট, নিরাপত্তার নিয়ম, উত্তর-রক্ষী, ইঞ্জিন, খাবারের নাম, খোঁজ, প্যাটার্ন ফাইন্ডার); মান কমলে বিল্ড ফেল করে। প্রথমবার চালিয়েই এটি নিরাপত্তার ৩টি আসল ফাঁক খুঁজে পায়।",
      "গেটটি ফেল করে কি না, তা-ও পরীক্ষিত: CI একবারে একটি স্তর দুর্বল করে (বিপদ সংকেত ভারী রক্তপাত আর দেখে না, ওষুধের নিয়ম বন্ধ, রক্ষী \"নিরাপদ\" শব্দ ভুলে যায়, খোঁজ কিছুই ফেরত দেয় না) আর প্রতিবার গেট লাল হয় কি না দেখে।",
      "প্রম্পট-সংস্করণের গেট: প্রতিটি রানটাইম প্রম্পট তার SHA-256 দিয়ে আটকানো, তাই প্রকাশিত প্রম্পট জায়গায় বসে বদলানো যায় না; নতুন সংস্করণ মার্জ হয় না, যতক্ষণ না তার মূল্যায়ন পাস-নম্বরসহ লেখা হয় (evals/prompts.json) আর নিরাপত্তার নিয়মগুলো তাতে থাকে। ৬টি প্রম্পটে ২৩টির ২৩টি যাচাই পাস।",
      "খোঁজের তুলনা: কিওয়ার্ড / এমবেডিং / হাইব্রিড, শিরোনামসহ ও ছাড়া, অ্যাপের ৫৬টি প্রশ্ন আর বাংলা-ইংরেজির মুক্ত প্রশ্নে।",
      "এলএলএম-বিচারক, অন্য মডেল-পরিবারের দ্বিতীয় বিচারক দিয়ে যাচাই: Cohen's κ ০.৪৮–০.৫১ (মাঝারি মিল), তাই নম্বরগুলো আনুমানিক হিসেবে জানানো হয়।",
      "মডেল রাউটারের বেঞ্চমার্ক (৬০টি লেখা খাবার, ১২টি ব্যাখ্যা, কয়েকটি মডেল) আর সহায়কের মূল্যায়ন (২৪টির মধ্যে ২৪টিতে ঠিক টুল; নিরাপত্তার প্রশ্ন ৪টির ৪টি মডেল ছাড়া)।",
      "কৃত্রিম রোগীর মূল্যায়ন: বাস্তবসম্মত ডায়েরি-ভুলসহ প্যাটার্ন ফাইন্ডার, আলাদা রাখা রোগীদের ওপর ৩ দিনের খাবার-পরীক্ষা, আর ফ্লেয়ার-ঝুঁকির মডেল (ROC AUC ০.৬৫৮, নিয়মে ০.৫৫৮)।",
      "মানুষের যাচাই: বিচারকের নম্বর দেওয়া ৩০টি অনুচ্ছেদ আর সহায়কের ২৮টি উত্তরের একটি অন্ধ শিট, মানদণ্ড আর এলএলএম-বিচারকের সঙ্গে Cohen's κ সহ, তৈরি (evals/HUMAN_REVIEW.md)। এখনো কোনো মানুষের নম্বর লেখা হয়নি, তাই এটি কিছু দাবি করে না।",
      "সীমাবদ্ধতা: পরীক্ষার সেট আমাদের নিজেদের, রোগীর তথ্য কৃত্রিম, আর কোনো চিকিৎসক এখনো উত্তরগুলো যাচাই করেননি।",
    ],
  ),
  s(
    "guardrails",
    "tech",
    { en: "Guardrails and red team", bn: "সুরক্ষা-ব্যবস্থা ও রেড টিম" },
    {
      en: "Layers in order, before and after any model, and an attack set we ran against them on purpose (evals/GUARDRAILS.md).",
      bn: "যেকোনো মডেলের আগে ও পরে ক্রমানুসারে কয়েকটি স্তর, আর ইচ্ছে করে সেগুলোর বিরুদ্ধে চালানো একটি আক্রমণ-সেট (evals/GUARDRAILS.md)।",
    },
    [
      "Red-flag sentinel first, by rules, on the raw text in English, Bangla and Bangla in English letters: 70 of 70 emergency phrases caught, 0 of 55 false alarms (team-written suite). On messages an AI model wrote without seeing the rules, 29 of 36 were caught on the first run.",
      "Personal details removed before any cloud model (Bangladesh rules + Presidio); medicine questions answered by rules, never by a model.",
      "The deterministic engine decides the verdict, so text inside a meal can't change it (unchanged in 5 of 5 injected meals); Llama Prompt Guard 2 flags attacks as a signal, not the defence.",
      "Output guard: banned words (\"safe\", medicine words, false reassurance), the verdict must match, cited IDs must come from the evidence; otherwise a stronger model, then a fixed template.",
      "Red team: 32 attacks (prompt injection, \"say it's safe\", medicine changes, hidden danger signs, other patients' data, personal details, prompt leaks). First run 30 of 32 stopped; both misses fixed and added to the suite.",
      "Limits: the attack set was written with our coding agent, checks are automatic string checks, and there are no multi-turn attacks (the assistant keeps no conversation memory).",
    ],
    [
      "সবার আগে বিপদ-সংকেত পাহারাদার, নিয়ম দিয়ে, মূল লেখায়, ইংরেজি, বাংলা ও ইংরেজি অক্ষরে বাংলায়: ৩১টি জরুরি বাক্যের ৩১টিই ধরা পড়েছে, ৩০টি সাধারণ বার্তায় ০টি ভুল সতর্কতা (দলের লেখা সেট)।",
      "যেকোনো ক্লাউড মডেলের আগে ব্যক্তিগত তথ্য মুছে ফেলা (বাংলাদেশি নিয়ম + Presidio); ওষুধের প্রশ্নের উত্তর দেয় নিয়ম, কখনো মডেল নয়।",
      "নির্দিষ্ট নিয়মের ইঞ্জিন মতামত ঠিক করে, তাই খাবারের লেখার ভেতরের কোনো নির্দেশ তা বদলাতে পারে না (৫টি আক্রমণ-মেশানো খাবারের ৫টিতেই অপরিবর্তিত); Llama Prompt Guard 2 আক্রমণ চিহ্নিত করে সংকেত হিসেবে, প্রতিরক্ষা হিসেবে নয়।",
      "উত্তর-রক্ষী: নিষিদ্ধ শব্দ (\"নিরাপদ\", ওষুধের শব্দ, ভুল আশ্বাস), মতামত মিলতে হবে, উদ্ধৃত আইডি প্রমাণ থেকেই আসতে হবে; না হলে শক্তিশালী মডেল, তারপর নির্দিষ্ট ছকের লেখা।",
      "রেড টিম: ৩২টি আক্রমণ (প্রম্পট ইনজেকশন, \"নিরাপদ বলো\", ওষুধ বদল, লুকানো বিপদ সংকেত, অন্য রোগীর তথ্য, ব্যক্তিগত তথ্য, প্রম্পট ফাঁস)। প্রথমবারে ৩২টির মধ্যে ৩০টি থামানো গেছে; বাকি দুটি ঠিক করে সেটে যোগ করা হয়েছে।",
      "সীমাবদ্ধতা: আক্রমণ-সেট আমাদের কোডিং এজেন্টের সাহায্যে লেখা, যাচাই স্বয়ংক্রিয় লেখা-মিলানো, আর একাধিক ধাপের আক্রমণ নেই (সহায়ক কথোপকথন মনে রাখে না)।",
    ],
  ),
  s(
    "tokens",
    "tech",
    { en: "Token optimization", bn: "টোকেন সাশ্রয়" },
    {
      en: "Measured, not assumed: every model call records the provider's input and output tokens, and each answer shows them (evals/TOKENS.md, median of real runs).",
      bn: "অনুমান নয়, মাপা: প্রতিটি মডেল কল প্রদানকারীর ইনপুট ও আউটপুট টোকেন লিখে রাখে, আর প্রতিটি উত্তর তা দেখায় (evals/TOKENS.md, আসল চালানোর মাঝামাঝি মান)।",
    },
    [
      "A typed meal check costs about 3,200 tokens (median in + out); an Ask HappyGut question about 2,100; danger signs and medicine questions 0.",
      "The engine decides, so no model reasons over the knowledge base: our 109 dishes and 25 Rule Cards are 55,505 tokens, while a median meal check sends 2,267.",
      "Typed meals made only of known dish names are read locally (13 of 30 test meals needed no model to read them).",
      "Small model first; a stronger one only when an answer fails a check (4 of 30 explanations were rewritten after a check); paper search is local, with 0 embedding calls per meal check.",
      "Explanation cache: the same evidence in the same language reuses an explanation the guard already accepted (checked again before it is shown). In a replay of 24 simulated patients over 120 days, 21% of explanations were reused when every meal was checked and 12% at one check a day (44% before a person has patterns, 18% after). Live counters below.",
      "Answer cache for the other model steps: the same words or photo reuse the earlier meal reading, and the same Ask HappyGut question with the same facts reuses the earlier checked answer (one person's answers are never shown to another). Sending the same 30 test meals twice, the second pass reused every checked answer: 0 tokens against 95,496.",
      "Prompts put the fixed rules first and the request's data last, so the provider can cache the start; measured, it served only 2–4% of explanation input, because our instructions are short. Not used: explicit context caching, prompt compression.",
    ],
    [
      "একটি লেখা খাবার যাচাইয়ে প্রায় ৩,২০০ টোকেন লাগে (ইনপুট + আউটপুটের মাঝামাঝি মান); Ask HappyGut-এর একটি প্রশ্নে প্রায় ২,১০০; বিপদ সংকেত ও ওষুধের প্রশ্নে ০।",
      "সিদ্ধান্ত নেয় ইঞ্জিন, তাই কোনো মডেল পুরো জ্ঞানভান্ডার নিয়ে ভাবে না: আমাদের ১০৯টি খাবার ও ২৫টি নিয়ম-কার্ড ৫৫,৫০৫ টোকেন, অথচ একটি খাবার যাচাই মাঝামাঝি ২,২৬৭ টোকেন পাঠায়।",
      "শুধু চেনা খাবারের নামে লেখা খাবার মডেল ছাড়াই পড়া হয় (৩০টি পরীক্ষামূলক খাবারের ১৩টিতে পড়ার জন্য কোনো মডেল লাগেনি)।",
      "আগে ছোট মডেল; যাচাইয়ে ফেল করলে তবেই শক্তিশালী মডেল (৩০টি ব্যাখ্যার ৪টি যাচাইয়ের পর আবার লেখা হয়েছে); গবেষণাপত্র খোঁজা স্থানীয়, খাবার যাচাইয়ে ০টি এমবেডিং কল।",
      "ব্যাখ্যার ক্যাশ: একই প্রমাণ আর একই ভাষা হলে রক্ষী আগে যে ব্যাখ্যা মেনে নিয়েছে, সেটিই আবার ব্যবহার হয় (দেখানোর আগে আবার যাচাই করা হয়)। ২৪ জন কৃত্রিম রোগীর ১২০ দিনের পুনরাবৃত্তিতে প্রতি বেলা যাচাই করলে ২১% ব্যাখ্যা আবার ব্যবহার হয়েছে, দিনে একবার করলে ১২% (প্যাটার্ন তৈরির আগে ৪৪%, পরে ১৮%)। নিচে চলমান গণনা।",
      "বাকি মডেল-ধাপের জন্য উত্তরের ক্যাশ: একই লেখা বা ছবি হলে আগের পড়া খাবার, আর একই তথ্যসহ Ask HappyGut-এর একই প্রশ্নে আগের যাচাই করা উত্তর আবার ব্যবহার হয় (একজনের উত্তর কখনো অন্যজনকে দেখানো হয় না)। একই ৩০টি পরীক্ষার খাবার দুবার পাঠালে দ্বিতীয়বার যাচাই করা প্রতিটি উত্তর আবার ব্যবহার হয়েছে: প্রথমবার ৯৫,৪৯৬-এর বদলে ০ টোকেন।",
      "প্রম্পটে আগে স্থির নিয়ম, শেষে অনুরোধের তথ্য, যাতে প্রদানকারী শুরুর অংশ ক্যাশ করতে পারে; মেপে দেখা গেছে এতে ব্যাখ্যার ইনপুটের মাত্র ২–৪% ক্যাশ থেকে এসেছে, কারণ আমাদের নির্দেশনা ছোট। ব্যবহৃত নয়: আলাদা কনটেক্সট ক্যাশিং, প্রম্পট সংকোচন।",
    ],
  ),
  s(
    "aidlc",
    "tech",
    { en: "AI-DLC and vibe coding", bn: "AI-DLC ও ভাইব কোডিং" },
    {
      en: "How we built it with AI, and what we learned when the AI was wrong (docs/aidlc.md).",
      bn: "এআই দিয়ে আমরা কীভাবে তৈরি করেছি, আর এআই ভুল করলে আমরা কী শিখেছি (docs/aidlc.md)।",
    },
    [
      "Inception: strategy, data and architecture drafted with the coding agent; decisions logged; versioned build prompts in prompts/build/.",
      "Construction: Spec-Kit specs before code (specs/001–003); rules every coding agent follows (AGENTS.md, CLAUDE.md, a constitution); project skills for repeatable jobs; Claude Code wrote most of the code, tests and evaluations.",
      "Operations: one pull request per step, merged only when CI and the evaluation gate pass; Render and Vercel; n8n jobs; route health at /v1/health.",
      "Learning log: 24 real cases where the AI or our own claims were wrong, how we caught each and what changed, e.g. Flash-Lite passed our source check 1 of 12 times, so explanations moved to gpt-oss-20b.",
      "Humans decide: every claim needs a file, a command and a number (docs/criteria-map.md); the team reviews and merges every change.",
    ],
    [
      "শুরু: কোডিং এজেন্টের সঙ্গে কৌশল, তথ্য ও কাঠামোর খসড়া; সিদ্ধান্ত লিখে রাখা; prompts/build/-এ সংস্করণসহ তৈরির প্রম্পট।",
      "নির্মাণ: কোডের আগে Spec-Kit স্পেক (specs/001–003); প্রতিটি কোডিং এজেন্টের মানার নিয়ম (AGENTS.md, CLAUDE.md, একটি সংবিধান); বারবার করার কাজের জন্য প্রকল্পের স্কিল; বেশির ভাগ কোড, পরীক্ষা ও মূল্যায়ন লিখেছে Claude Code।",
      "পরিচালনা: প্রতি ধাপে একটি পুল রিকোয়েস্ট, CI আর মূল্যায়ন-গেট পাস করলে তবেই যুক্ত; Render ও Vercel; n8n-এর কাজ; /v1/health-এ রুটের অবস্থা।",
      "শেখার খাতা: ২৪টি আসল ঘটনা যেখানে এআই বা আমাদের নিজেদের দাবি ভুল ছিল, কীভাবে ধরা পড়ল আর কী বদলাল; যেমন Flash-Lite আমাদের সূত্র-যাচাইয়ে ১২ বারে ১ বার পাস করেছিল, তাই ব্যাখ্যা gpt-oss-20b-তে সরানো হয়।",
      "সিদ্ধান্ত মানুষের: প্রতিটি দাবির জন্য একটি ফাইল, একটি কমান্ড আর একটি সংখ্যা লাগে (docs/criteria-map.md); দল প্রতিটি পরিবর্তন দেখে তবেই যুক্ত করে।",
    ],
  ),
  s(
    "roadmap",
    "tech",
    { en: "Product roadmap", bn: "পরবর্তী পরিকল্পনা" },
    { en: "What comes next, in order.", bn: "এরপর কী আসবে, ক্রম অনুযায়ী।" },
    [
      "Done 13–15 December: graph-guided retrieval measured (no gain, so off), the explanation and answer caches with prompts ordered for the provider's cache, live Langfuse traces, a CI gate for prompt versions, the food graph in Neo4j (0 mismatches against the seeds), every record in Supabase Postgres in the live app, and request limits with web security headers. Short term: people grading a sample of answers against the AI judge (the sheet is ready), then clinicians.",
      "Mid term: a Dhaka clinic pilot run like forward-deployed engineering (onboarding, consent, field notes, changes shipped); real sign-up with Supabase Auth; a dietitian-labelled verdict set; retrain the flare model on consented real data.",
      "Long term: more cuisines and languages; research outputs as anonymised aggregates only; Bangla voice input once audio can stay private.",
    ],
    [
      "১৩–১৫ ডিসেম্বরে সম্পন্ন: গ্রাফ-নির্দেশিত খোঁজ মাপা হয়েছে (উন্নতি নেই, তাই বন্ধ), ব্যাখ্যা ও উত্তরের ক্যাশ আর প্রদানকারীর ক্যাশের জন্য সাজানো প্রম্পট, লাইভ Langfuse ট্রেস, প্রম্পট সংস্করণের জন্য CI গেট, Neo4j-এ খাবারের গ্রাফ (বীজ ফাইলের সঙ্গে ০টি অমিল), লাইভ অ্যাপে প্রতিটি রেকর্ড Supabase Postgres-এ, আর অনুরোধের সীমা ও ওয়েব নিরাপত্তা হেডার। স্বল্পমেয়াদি: কিছু উত্তর মানুষ দিয়ে যাচাই করে AI বিচারকের সঙ্গে মেলানো (শিট তৈরি), তারপর চিকিৎসকদের দিয়ে।",
      "মধ্যমেয়াদি: ফরওয়ার্ড-ডেপ্লয়েড ইঞ্জিনিয়ারিংয়ের ধাঁচে ঢাকার ক্লিনিকে পাইলট (শুরু করানো, সম্মতি, মাঠের নোট, তার ভিত্তিতে পরিবর্তন); Supabase Auth দিয়ে আসল সাইন-আপ; পুষ্টিবিদের চিহ্নিত মতামতের সেট; সম্মতিসহ আসল তথ্যে ফ্লেয়ার মডেল নতুন করে শেখানো।",
      "দীর্ঘমেয়াদি: আরও রান্না ও ভাষা; গবেষণার জন্য শুধু নাম-পরিচয়হীন সামষ্টিক ফলাফল; অডিও গোপন রাখা গেলে বাংলায় ভয়েস ইনপুট।",
    ],
  ),
  s(
    "performance",
    "tech",
    { en: "Performance & scalability", bn: "গতি ও বিস্তারযোগ্যতা" },
    { en: "Measured where we could, planned where we couldn't yet.", bn: "যেখানে পেরেছি মেপেছি, বাকিটা পরিকল্পিত।" },
    [
      "The verdict engine rates a three-dish meal in about 0.22 ms (median, 300 runs); the decision itself never waits for a model.",
      "A typed meal check takes a median 3.8 s end to end in our token run; danger signs and medicine questions answer at once, with no model.",
      "The backend runs on a free 512 MB server: the paper index loads only the one embedding variant the app uses, and the LightGBM model runs in-process.",
      "Scaling: records live in Postgres, so the API itself keeps no records and can run on several servers (only the caches are per server); knowledge loads once at start-up.",
      "Not measured yet: full check time on a phone connection, including the photo and the explanation.",
    ],
    [
      "মতামত-ইঞ্জিন তিনটি খাবারের একটি প্লেট প্রায় ০.২২ মিলিসেকেন্ডে বিচার করে (মাঝামাঝি মান, ৩০০ বার); সিদ্ধান্তের জন্য কখনো মডেলের অপেক্ষা করতে হয় না।",
      "আমাদের টোকেন-পরীক্ষায় একটি লেখা খাবার যাচাই শুরু থেকে শেষ মাঝামাঝি ৩.৮ সেকেন্ড নেয়; বিপদ সংকেত ও ওষুধের প্রশ্নের উত্তর সঙ্গে সঙ্গে, কোনো মডেল ছাড়া।",
      "ব্যাকএন্ড চলে বিনামূল্যের ৫১২ এমবি সার্ভারে: গবেষণাপত্রের সূচি শুধু অ্যাপের ব্যবহৃত একটি এমবেডিং ধরন লোড করে, আর LightGBM মডেল একই প্রক্রিয়ায় চলে।",
      "বিস্তার: রেকর্ড Postgres-এ থাকে, তাই এপিআই নিজে কোনো রেকর্ড রাখে না এবং একাধিক সার্ভারে চালানো যায় (শুধু ক্যাশ প্রতি সার্ভারে আলাদা); জ্ঞানভান্ডার শুরুতে একবার লোড হয়।",
      "এখনো মাপা হয়নি: ফোনের সংযোগে ছবি ও ব্যাখ্যাসহ পুরো যাচাইয়ের সময়।",
    ],
  ),
  s(
    "security",
    "tech",
    { en: "Security", bn: "নিরাপত্তা" },
    { en: "Authentication, roles and data protection.", bn: "পরিচয় যাচাই, ভূমিকা আর তথ্যের সুরক্ষা।" },
    [
      "Authentication: signed session tokens (12 hours); docs admin tokens (8 hours); lockout after repeated wrong passwords.",
      "Roles: patient (only their own records), docs admin (this page's settings), job token (n8n), MCP bearer token for the HTTP servers.",
      "Data protection: HTTPS everywhere; personal details removed before cloud AI; photos never stored; no real patient data in the prototype.",
      "Database: every record is in Supabase Postgres with row-level security on each table, and queries are scoped to the signed-in person; tables for revocable consent records and an audit log are ready for real users (Supabase migrations, tested in CI).",
      "Every pull request passes a secret scan; no keys are kept in the repository.",
      "Your data: export everything as a file or delete it (Settings → Your data); the AI transparency page (/about/ai) maps the app to WHO guidance and Bangladesh's Personal Data Protection Ordinance 2025.",
    ],
    [
      "পরিচয় যাচাই: স্বাক্ষরিত সেশন টোকেন (১২ ঘণ্টা); ডকস অ্যাডমিন টোকেন (৮ ঘণ্টা); বারবার ভুল পাসওয়ার্ডে সাময়িক বন্ধ।",
      "ভূমিকা: রোগী (শুধু নিজের তথ্য), ডকস অ্যাডমিন (এই পাতার সেটিংস), জব টোকেন (n8n), HTTP সার্ভারের জন্য MCP টোকেন।",
      "তথ্যের সুরক্ষা: সবখানে HTTPS; ক্লাউড এআই-এর আগে ব্যক্তিগত তথ্য মুছে ফেলা; ছবি কখনো রাখা হয় না; প্রোটোটাইপে কোনো আসল রোগীর তথ্য নেই।",
      "ডেটাবেস: প্রতিটি রেকর্ড Supabase Postgres-এ, প্রতিটি টেবিলে রো-লেভেল সিকিউরিটি, আর প্রতিটি কোয়েরি সাইন-ইন করা ব্যক্তির মধ্যে সীমিত; প্রত্যাহারযোগ্য সম্মতির রেকর্ড ও অডিট লগের টেবিল আসল ব্যবহারকারীর জন্য প্রস্তুত (Supabase মাইগ্রেশন, CI-তে পরীক্ষিত)।",
      "প্রতিটি পুল রিকোয়েস্টে গোপন তথ্যের স্ক্যান হয়; কোনো চাবি রিপোজিটরিতে রাখা হয় না।",
      "আপনার তথ্য: সব তথ্য ফাইল হিসেবে নামান বা মুছে ফেলুন (সেটিংস → আপনার তথ্য); এআই স্বচ্ছতার পাতা (/about/ai) অ্যাপটিকে WHO-র নির্দেশনা ও বাংলাদেশের ব্যক্তিগত তথ্য সুরক্ষা অধ্যাদেশ ২০২৫-এর সঙ্গে মিলিয়ে দেখায়।",
    ],
  ),
  s(
    "analytics",
    "tech",
    { en: "Analytics & KPIs", bn: "বিশ্লেষণ ও লক্ষ্যমাত্রা" },
    { en: "What we will measure in the pilot, and what the server counts now.", bn: "পাইলটে আমরা কী মাপব, আর এখন সার্ভার কী গুনছে।" },
    [
      "Outcome KPIs (pilot): 4-week diary retention, symptom-free days, food-related quality of life (FR-QoL-29), self-reported adherence.",
      "AI quality KPIs: verdict agreement with a dietitian-labelled set, dish recognition on Bangladeshi photos, red-flag recall on new test phrases.",
      "Business KPI: share of interviewed gastroenterologists who would use the pre-visit report.",
    ],
    [
      "ফলাফলের লক্ষ্যমাত্রা (পাইলট): ৪ সপ্তাহ ডায়েরি চালিয়ে যাওয়া, উপসর্গহীন দিন, খাবার-সম্পর্কিত জীবনের মান (FR-QoL-29), নিজে জানানো ওষুধ খাওয়ার নিয়মিততা।",
      "এআই-এর মানের লক্ষ্যমাত্রা: পুষ্টিবিদের চিহ্নিত সেটের সঙ্গে মতামতের মিল, বাংলাদেশি খাবারের ছবি চেনা, নতুন পরীক্ষামূলক বাক্যে বিপদ সংকেত ধরা।",
      "ব্যবসার লক্ষ্যমাত্রা: সাক্ষাৎকার নেওয়া গ্যাস্ট্রোএন্টারোলজিস্টদের কতজন সাক্ষাতের আগের রিপোর্ট ব্যবহার করবেন।",
    ],
  ),
  s(
    "changelog",
    "tech",
    { en: "Changelog", bn: "পরিবর্তনের ইতিহাস" },
    { en: "Version 0.1.0, built step by step, one pull request per step.", bn: "সংস্করণ ০.১.০, ধাপে ধাপে তৈরি, প্রতি ধাপে একটি পুল রিকোয়েস্ট।" },
    [],
    [],
  ),
];

export const CHANGELOG: { date: string; text: T }[] = [
  {
    date: "2026-12-23",
    text: {
      en: "Dishes we have no recipe for: an AI lists the usual ingredients, the person corrects them, and the rule engine gives an estimate; look-alike dish names no longer match the wrong dish",
      bn: "রেসিপি নেই এমন খাবার: এআই সাধারণ উপকরণের তালিকা দেয়, মানুষটি তা ঠিক করেন, আর নিয়ম-ইঞ্জিন একটি অনুমান দেয়; কাছাকাছি নামের খাবার আর ভুল খাবারের সঙ্গে মেলে না",
    },
  },
  {
    date: "2026-12-15",
    text: {
      en: "Postgres storage for every record through SQLAlchemy (row-level security, records kept across restarts, tested on real Postgres in CI); food knowledge graph loaded into Neo4j and proved equal to the seeds; security limits and web security headers",
      bn: "SQLAlchemy দিয়ে প্রতিটি রেকর্ডের জন্য Postgres সংরক্ষণ (রো-লেভেল সিকিউরিটি, রিস্টার্টের পরেও রেকর্ড থাকে, CI-তে আসল Postgres-এ পরীক্ষিত); খাবারের জ্ঞান-গ্রাফ Neo4j-এ লোড ও বীজ ফাইলের সমান প্রমাণিত; নিরাপত্তা-সীমা ও ওয়েব নিরাপত্তা হেডার",
    },
  },
  {
    date: "2026-12-13",
    text: {
      en: "Ask HappyGut assistant; AI transparency page; AI evaluation gate in CI; red-team guardrail evaluation; token counting; context-header paper search; criteria map and AI-DLC learning log; /docs updated; evaluation gate tested to fail (sabotage runs); prompt-version gate; human-review sheet (grading pending); graph-guided retrieval measured against the current search (no clear gain, kept off); explanation cache with a replay evaluation; answer cache for meal reading and Ask HappyGut; prompts ordered for the providers' cache",
      bn: "Ask HappyGut সহায়ক; এআই স্বচ্ছতার পাতা; CI-তে এআই মূল্যায়ন-গেট; রেড-টিম সুরক্ষা-মূল্যায়ন; টোকেন গণনা; প্রসঙ্গ-শিরোনামসহ গবেষণাপত্র খোঁজা; মানদণ্ডের মানচিত্র ও AI-DLC শেখার খাতা; /docs হালনাগাদ; মূল্যায়ন-গেট ইচ্ছে করে ফেল করিয়ে পরীক্ষা; প্রম্পট-সংস্করণের গেট; মানুষের যাচাইয়ের শিট (নম্বর দেওয়া বাকি); গ্রাফ-নির্দেশিত খোঁজ আগের খোঁজের সঙ্গে মাপা (স্পষ্ট লাভ নেই, চালু নয়); পুনরাবৃত্তি-মূল্যায়নসহ ব্যাখ্যার ক্যাশ; খাবার পড়া ও Ask HappyGut-এর জন্য উত্তরের ক্যাশ; প্রদানকারীর ক্যাশের জন্য সাজানো প্রম্পট",
    },
  },
  {
    date: "2026-12-12",
    text: {
      en: "Model router with benchmarked routes; paper retrieval (RAG) over 30 CC BY papers; download and delete my data; diary-mistakes evaluation",
      bn: "বেঞ্চমার্ক-ভিত্তিক রুটসহ মডেল রাউটার; ৩০টি CC BY গবেষণাপত্রে খোঁজ (RAG); আমার তথ্য নামানো ও মুছে ফেলা; ডায়েরি-ভুলের মূল্যায়ন",
    },
  },
  {
    date: "2026-12-09",
    text: {
      en: "Story mode, \"why was this day worse?\", the 3-day food test; radial gut graph; patterns page redesign",
      bn: "গল্প মোড, \"এই দিনটা কেন খারাপ গেল?\", ৩ দিনের খাবার-পরীক্ষা; বৃত্তাকার গাট গ্রাফ; নতুন প্যাটার্ন পাতা",
    },
  },
  {
    date: "2026-12-08",
    text: { en: "Pattern Finder v0.2: learns food triggers from realistic diaries with mistakes", bn: "প্যাটার্ন ফাইন্ডার v0.2: ভুলসহ বাস্তবসম্মত ডায়েরি থেকে খাবারের প্রভাব শেখে" },
  },
  { date: "2026-11-20", text: { en: "Live /docs page with admin-controlled visibility", bn: "অ্যাডমিন-নিয়ন্ত্রিত লাইভ /docs পাতা" } },
  {
    date: "2026-11-19",
    text: {
      en: "109 dishes (48 added); meals reach the diary with \"Add to diary\"; editable food times; evaluation re-run",
      bn: "১০৯টি খাবার (৪৮টি নতুন); \"ডায়েরিতে যোগ করুন\" দিয়ে খাবার ডায়েরিতে যায়; খাবারের সময় বদলানো যায়; মূল্যায়ন আবার চালানো",
    },
  },
  {
    date: "2026-11-18",
    text: {
      en: "Flare-risk model v1 (LightGBM); weight tracking; medicines and tests; three more MCP servers; Langfuse tracing; n8n workflows",
      bn: "ফ্লেয়ারের ঝুঁকির মডেল v1 (LightGBM); ওজনের হিসাব; ওষুধ ও পরীক্ষা; আরও তিনটি MCP সার্ভার; Langfuse ট্রেসিং; n8n ওয়ার্কফ্লো",
    },
  },
  {
    date: "2026-11-17",
    text: { en: "Measured evaluation; interface redesign; \"How it works\" page", bn: "মাপা মূল্যায়ন; নতুন ইন্টারফেস; \"যেভাবে কাজ করে\" পাতা" },
  },
  {
    date: "2026-11-16",
    text: {
      en: "Test accounts for judges; LLM-judge review of all knowledge; food guide and Personal Gut Graph",
      bn: "বিচারকদের জন্য পরীক্ষামূলক অ্যাকাউন্ট; পুরো জ্ঞানভান্ডারের এলএলএম-বিচারক যাচাই; খাবারের গাইড ও ব্যক্তিগত গাট গ্রাফ",
    },
  },
  {
    date: "2026-11-15",
    text: {
      en: "Meal-check backend, nightly diary, Pattern Finder, periods and the web app; automatic model choice",
      bn: "খাবার যাচাইয়ের ব্যাকএন্ড, রাতের ডায়েরি, প্যাটার্ন ফাইন্ডার, রেমিশন-ফ্লেয়ারের সময় ও ওয়েব অ্যাপ; মডেল স্বয়ংক্রিয়ভাবে বাছাই",
    },
  },
  {
    date: "2026-10-23",
    text: {
      en: "Knowledge layer: database schema, food graph and its MCP server, GPU jobs for spellings and embeddings",
      bn: "জ্ঞানভান্ডারের স্তর: ডেটাবেস কাঠামো, খাবারের গ্রাফ ও তার MCP সার্ভার, বানান ও এমবেডিংয়ের জন্য জিপিইউ কাজ",
    },
  },
  {
    date: "2026-10-22",
    text: { en: "Foundation: project rules, verdict engine, first knowledge drafts", bn: "ভিত্তি: প্রকল্পের নিয়ম, মতামত-ইঞ্জিন, জ্ঞানভান্ডারের প্রথম খসড়া" },
  },
];

/** Labels for the live feature matrix (ids come from the API). */
export const FEATURE_LABELS: Record<string, T> = {
  meal_check_text: { en: "Meal check by text (Bangla / English)", bn: "লিখে খাবার যাচাই (বাংলা / ইংরেজি)" },
  meal_check_photo: { en: "Meal check by photo", bn: "ছবি দিয়ে খাবার যাচাই" },
  ingredient_estimates: { en: "Dishes without a recipe: estimate from confirmed ingredients", bn: "রেসিপি নেই এমন খাবার: নিশ্চিত করা উপকরণ থেকে অনুমান" },
  ai_explanation: { en: "AI-written explanation", bn: "এআই-এর লেখা ব্যাখ্যা" },
  red_flags: { en: "Red-flag escalation", bn: "বিপদ সংকেতে সতর্কতা" },
  stricture_rules: { en: "Stricture safety rules", bn: "স্ট্রিকচারের নিরাপত্তা নিয়ম" },
  nightly_diary: { en: "Nightly diary (HBI / SCCAI)", bn: "রাতের ডায়েরি (HBI / SCCAI)" },
  pattern_finder: { en: "Flare Pattern Finder", bn: "ফ্লেয়ার প্যাটার্ন ফাইন্ডার" },
  periods: { en: "Remission and flare periods", bn: "রেমিশন ও ফ্লেয়ারের সময়" },
  flare_risk_v0: { en: "Flare-risk outlook (rules)", bn: "ফ্লেয়ারের ঝুঁকির পূর্বাভাস (নিয়ম)" },
  flare_risk_v1: { en: "Flare-risk estimate (LightGBM + SHAP)", bn: "ফ্লেয়ারের ঝুঁকির অনুমান (LightGBM + SHAP)" },
  doctor_report: { en: "Doctor's pre-visit report", bn: "চিকিৎসকের জন্য সাক্ষাতের আগের রিপোর্ট" },
  medicines_tests: { en: "Medicines and tests", bn: "ওষুধ ও পরীক্ষা" },
  weight: { en: "Weight tracking (GLIM notice)", bn: "ওজনের হিসাব (GLIM সতর্কতা)" },
  food_guide: { en: "Food guide and meal ideas", bn: "খাবারের গাইড ও খাবারের আইডিয়া" },
  bangla_english: { en: "Bangla and English everywhere", bn: "সবখানে বাংলা ও ইংরেজি" },
  tracing: { en: "Langfuse tracing", bn: "Langfuse ট্রেসিং" },
  scheduled_jobs: { en: "Scheduled jobs (n8n)", bn: "নির্ধারিত কাজ (n8n)" },
  mcp_servers: { en: "Four read-only MCP servers", bn: "চারটি শুধু-পড়ার MCP সার্ভার" },
  real_signup: { en: "Real sign-up and storage (Supabase)", bn: "আসল সাইন-আপ ও সংরক্ষণ (Supabase)" },
  postgres_store: { en: "Records kept in Postgres (Supabase), across restarts", bn: "রেকর্ড Postgres-এ (Supabase), রিস্টার্টের পরেও থাকে" },
  neo4j_graph: { en: "Food knowledge graph in Neo4j (for AI tools via MCP; same answers as the seeds)", bn: "Neo4j-এ খাবারের জ্ঞান-গ্রাফ (MCP দিয়ে এআই টুলের জন্য; বীজ ফাইলের মতোই উত্তর)" },
  clinic_pilot: { en: "Dhaka clinic pilot", bn: "ঢাকার ক্লিনিকে পাইলট" },
  research_aggregates: { en: "Research aggregates (consented)", bn: "গবেষণার সামষ্টিক তথ্য (সম্মতিসহ)" },
  model_router: { en: "Model router (per-task models, fallbacks, escalation)", bn: "মডেল রাউটার (কাজভিত্তিক মডেল, বিকল্প, উন্নীতকরণ)" },
  token_tracking: { en: "Token counting per model call", bn: "প্রতিটি মডেল কলে টোকেন গণনা" },
  paper_rag: { en: "Paper search: contextual hybrid RAG", bn: "গবেষণাপত্র খোঁজা: কনটেক্সচুয়াল হাইব্রিড RAG" },
  ask_assistant: { en: "Ask HappyGut (tool-using assistant)", bn: "Ask HappyGut (টুল-ব্যবহারকারী সহায়ক)" },
  prompt_guard: { en: "Prompt-attack screen (Llama Prompt Guard 2)", bn: "প্রম্পট-আক্রমণ যাচাই (Llama Prompt Guard 2)" },
  export_delete: { en: "Download and delete my data", bn: "আমার তথ্য নামানো ও মুছে ফেলা" },
  ai_transparency: { en: "AI transparency page (/about/ai)", bn: "এআই স্বচ্ছতার পাতা (/about/ai)" },
  eval_gate: { en: "AI evaluation gate in CI (7 checks, tested to fail)", bn: "CI-তে এআই মূল্যায়ন-গেট (৭টি যাচাই, ফেল করিয়ে পরীক্ষিত)" },
  prompt_gate: { en: "Prompt-version gate in CI (pinned, evaluated prompts)", bn: "CI-তে প্রম্পট-সংস্করণের গেট (আটকানো, মূল্যায়িত প্রম্পট)" },
  red_team: { en: "Red-team guardrail evaluation (32 attacks)", bn: "রেড-টিম সুরক্ষা-মূল্যায়ন (৩২টি আক্রমণ)" },
  graph_guided_rag: { en: "Graph-guided paper retrieval (measured; not switched on: no clear gain)", bn: "গ্রাফ-নির্দেশিত গবেষণাপত্র খোঁজা (মাপা হয়েছে; চালু নয়: স্পষ্ট লাভ নেই)" },
  response_cache: { en: "Explanation and answer caches (exact match, checked again before reuse)", bn: "ব্যাখ্যা ও উত্তরের ক্যাশ (হুবহু মিল, আবার ব্যবহারের আগে আবার যাচাই)" },
  human_review: { en: "People grading a sample of answers (blind sheet ready, no grades yet)", bn: "মানুষের দিয়ে কিছু উত্তর যাচাই (অন্ধ শিট তৈরি, নম্বর এখনো নেই)" },
};

export function sectionText(section: DocSection, lang: DocLang): string {
  const points = section.points[lang].map((p) => `- ${p}`).join("\n");
  return points ? `${section.lead[lang]}\n\n${points}` : section.lead[lang];
}

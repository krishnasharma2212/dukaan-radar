/* What to say at the counter. UP and the rest of India need different words: the website order is UP's. */
'use strict';

const inUP = shop => /uttar pradesh|\bU\.?P\.?\b/i.test(shop.address || '');

function talk(shop, how, me) {
  const mine = me || '[aapka naam]', name = shop.name, hospital = shop.kind === 'hospital', up = inUP(shop);
  if (how === 'visit') {
    return up ? [
      ['me', hospital
        ? 'Namaste ji. FSDA ka 1 October ka aadesh hai: hospital ke andar ki pharmacy ki website ho, usme dawaiyon ki price list, aur counter par QR. Aapke yahan lag gaya kya?'
        : 'Namaste ji. Aapke counter par payment ka QR toh hai. FSDA ka 1 October ka aadesh hai: ek aur QR lagana hai, dukaan ki website ka. Lag gaya kya?'],
      ['them', '"Nahi" ya "Ye kya hai?"'],
      ['me', 'Ye dekhiye sample. Licence, pharmacist, stock, sab isme aa jaata hai. Main bana ke deta hoon, poster bhi.'],
      ['them', '"Kitna lagega?"'],
      ['me', '600 rupaye mahina. Stock har hafte badalna padta hai: aap sirf file WhatsApp karna, baaki mera kaam.'],
      ['warn', 'Seedha bolo ki aap website banate ho, sarkari aadmi nahi ho. Daraana nahi hai.'],
    ] : [
      ['me', 'Namaste ji. Grahak pehle phone karke poochte hain ki dawai hai ya nahi? Aapki dukaan ki website bana deta hoon: counter ka QR scan karke woh khud dekh lenge.'],
      ['me', 'Ye dekhiye sample. Stock har hafte main badlunga, aap sirf file WhatsApp karna. 600 rupaye mahina.'],
      ['warn', 'Website ka aadesh sirf Uttar Pradesh ka hai. Yahan "sarkari rule hai" mat bolna.'],
    ];
  }
  if (how === 'call') {
    return [
      ['me', `Namaste ji, ${name} se baat ho rahi hai? Main ${mine}, website banata hoon. 20 second loon?`],
      ['me', up
        ? 'FSDA ke 1 October ke aadesh wali website aur counter ka QR, aapka ho gaya kya?'
        : 'Aapki dukaan ki website bana deta hoon, jisme grahak stock dekh sake.'],
      ['me', 'Main paas mein hi hoon. Aaj 5 minute mein sample dikha doon? Aap dukaan par kab milte hain?'],
      ['them', '"Nahi chahiye"'],
      ['me', 'Theek hai ji, dhanyavaad.'],
      ['warn', 'Ek dukaan, ek call. Mana kiya toh "Mana kiya" dabao, dobara mat karna. Apne number se din mein 100 call karoge toh number band ho sakta hai: pehle dukaan par jao.'],
    ];
  }
  return [
    ['me', `Namaste ji, main ${mine}. ${name} ke liye website aur counter ka QR bana deta hoon${up ? ' (FSDA UP ka 1 October 2026 ka aadesh)' : ''}. Sample bhej doon? Nahi chahiye toh NAHI likh dijiye, dobara message nahi karunga.`],
    ['warn', 'Ek dukaan ko ek hi message. Sabko ek saath bhejoge toh WhatsApp number band kar deta hai.'],
  ];
}

const ENDINGS = {
  done: '',
  stopped: 'Roka hua hai. "Aage badhao" se wahin se chalega.',
  paused: 'Is baar ki limit poori hui. "Aage badhao" se baaki hissa dekho.',
  blocked: 'Google ne abhi rok diya hai. Jo mila woh save hai. 1-2 ghante baad "Aage badhao" dabao.',
  offline: 'Internet ruk gaya. Jo mila woh save hai. Theek hote hi "Aage badhao" dabao.',
  changed: 'Google Maps ne list ka format badal diya hai. GitHub se Dukaan Radar ka naya version download karo.',
};

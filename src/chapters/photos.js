// Frank Hurley's photographs, shown as each chapter ends (public domain,
// via Wikimedia Commons). Hurley stayed at Point Wild, so no photographs
// exist of the boat journey or the crossing; the captions say what each
// picture actually shows and when it was taken.
const src = f => `${import.meta.env.BASE_URL}photos/${f}`;

export const PHOTOS = [
  {
    src: src('1-launch.jpg'),
    kicker: 'Photograph attributed to Frank Hurley',
    caption: 'The <em>James Caird</em> is launched from Point Wild, 24 April 1916.',
    credit: 'Attributed to Frank Hurley · published in Shackleton’s <em>South</em> (1919)',
  },
  {
    src: src('2-farewell.jpg'),
    caption: 'The twenty-two men staying behind on Elephant Island wave the boat away, 24 April 1916.',
    credit: 'Frank Hurley · lantern slide, State Library of New South Wales',
  },
  {
    src: src('3-endurance.jpg'),
    caption: 'What they had lost: the <em>Endurance</em> lit by flash in the Weddell Sea ice, 1915. The ice crushed her that October; she sank in November.',
    credit: 'Frank Hurley · State Library of New South Wales',
  },
  {
    src: src('4-point-wild.jpg'),
    caption: 'Meanwhile at Point Wild, the men left behind wait in front of the hut they made from their two remaining boats, turned upside down. 1916.',
    credit: 'Frank Hurley',
  },
  {
    src: src('5-south-georgia.jpg'),
    caption: 'No one photographed the crossing. Hurley took this, the Hamberg Glacier on South Georgia, in late 1914, when the <em>Endurance</em> called there on her way south.',
    credit: 'Frank Hurley · National Maritime Museum, Greenwich',
  },
  {
    src: src('6-rescue.jpg'),
    caption: 'Rescue: the <em>Yelcho</em> offshore as her boat takes the Point Wild party off, 1916.',
    credit: 'Frank Hurley · hand-coloured lantern slide, State Library of New South Wales',
  },
];

// The game's rules, apart from drawing, so that tests can run them without a browser.

/** The box's angle after `seconds`, in radians. */
export function turn(angle, seconds) {
  return (angle + seconds) % (Math.PI * 2)
}

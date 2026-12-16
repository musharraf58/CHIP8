"""The console: window, keypad, sound and the 60 FPS main loop (week 2).

    python main.py roms/games/br8kout.ch8
    python main.py roms/tests/2-ibm-logo.ch8 --ipf 11 --trace
    python main.py roms/games/br8kout.ch8 --record results/my_br8kout --seconds 120

Keys
    CHIP-8 keypad        your keyboard
      1 2 3 C              1 2 3 4
      4 5 6 D              Q W E R
      7 8 9 E              A S D F
      A 0 B F              Z X C V

    P          pause / continue
    N          step: run ONE instruction while paused (and print it)
    Backspace  reset (reload the game)
    T          trace on / off (prints every instruction in the terminal)
    + / -      more / fewer instructions per frame
    Esc        quit
"""

import argparse
import os
import sys
from array import array

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

import variant  # noqa: E402
from chip8 import Chip8, Chip8Error, SCREEN_W, SCREEN_H  # noqa: E402
from chip8.stats import Recorder  # noqa: E402

SCALE = 10          # each CHIP-8 pixel is a 10 x 10 square
FPS = 60

KEYMAP = {
    pygame.K_1: 0x1, pygame.K_2: 0x2, pygame.K_3: 0x3, pygame.K_4: 0xC,
    pygame.K_q: 0x4, pygame.K_w: 0x5, pygame.K_e: 0x6, pygame.K_r: 0xD,
    pygame.K_a: 0x7, pygame.K_s: 0x8, pygame.K_d: 0x9, pygame.K_f: 0xE,
    pygame.K_z: 0xA, pygame.K_x: 0x0, pygame.K_c: 0xB, pygame.K_v: 0xF,
}


def make_beep(freq=440, volume=0.25, sample_rate=44100):
    """A square wave tone that we loop while the sound timer is above zero."""
    try:
        pygame.mixer.init(frequency=sample_rate, size=-16, channels=1)
    except pygame.error:
        return None                                    # no sound card: play silently
    period = sample_rate // freq
    amp = int(32767 * volume)
    one_period = [amp] * (period // 2) + [-amp] * (period - period // 2)
    samples = array("h", one_period * freq)            # about 1 second of tone
    return pygame.mixer.Sound(buffer=samples.tobytes())


def draw(screen, cpu):
    screen.fill(variant.BG_COLOUR)
    for y in range(SCREEN_H):
        row = y * SCREEN_W
        for x in range(SCREEN_W):
            if cpu.display[row + x]:
                screen.fill(variant.FG_COLOUR, (x * SCALE, y * SCALE, SCALE, SCALE))


def main():
    ap = argparse.ArgumentParser(description="Team F CHIP-8 console")
    ap.add_argument("rom")
    ap.add_argument("--ipf", type=int, default=11, help="instructions per frame (10-12)")
    ap.add_argument("--trace", action="store_true")
    ap.add_argument("--record", metavar="PREFIX",
                    help="save instruction counts + memory trace to PREFIX.json/.trace")
    ap.add_argument("--seconds", type=int, default=120, help="how long to record")
    args = ap.parse_args()

    cpu = Chip8()
    cpu.load_rom_file(args.rom)
    cpu.trace = args.trace
    recorder = Recorder(cpu) if args.record else None

    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W * SCALE, SCREEN_H * SCALE))
    clock = pygame.time.Clock()
    beep = make_beep()
    beep_playing = False
    paused = False
    ipf = args.ipf
    name = os.path.basename(args.rom)

    def set_title(extra=""):
        state = "PAUSED" if paused else f"{ipf} instr/frame"
        pygame.display.set_caption(f"CHIP-8 Team F - {name} - {state} {extra}")

    set_title()
    running = True
    while running:
        step_once = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in KEYMAP:
                    cpu.keys[KEYMAP[event.key]] = True
                elif event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_p:
                    paused = not paused
                    set_title()
                elif event.key == pygame.K_n and paused:
                    step_once = True
                elif event.key == pygame.K_BACKSPACE:
                    cpu.reset()
                elif event.key == pygame.K_t:
                    cpu.trace = not cpu.trace
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                    ipf = min(ipf + 1, 1000)
                    set_title()
                elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    ipf = max(ipf - 1, 1)
                    set_title()
            elif event.type == pygame.KEYUP and event.key in KEYMAP:
                cpu.keys[KEYMAP[event.key]] = False

        try:
            if not paused:
                cpu.run_frame(ipf)
                if recorder:
                    recorder.frames += 1
                    if recorder.frames == args.seconds * FPS:
                        recorder.save(args.record)
                        recorder.detach()
                        print(f"saved {args.record}.json and {args.record}.trace")
                        recorder = None
                        set_title("(recording saved)")
            elif step_once:
                op = cpu.step()
                print(f"step: {op:04X}  PC now {cpu.pc:03X}")
        except Chip8Error as err:
            print("CPU error:", err, file=sys.stderr)
            paused = True
            set_title("(error - see terminal)")

        # sound: beep while the sound timer is above zero
        if beep is not None:
            if cpu.beeping() and not paused and not beep_playing:
                beep.play(loops=-1)
                beep_playing = True
            elif (not cpu.beeping() or paused) and beep_playing:
                beep.stop()
                beep_playing = False

        if cpu.screen_changed:
            draw(screen, cpu)
            cpu.screen_changed = False
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()

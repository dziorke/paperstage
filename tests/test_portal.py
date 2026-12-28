"""GPU regression for portal masking, depth, camera roll and the clipped handoff."""
import numpy as np

from paperstage import passage as P, stage as R
from paperstage.lock import gpu_lock


def test_portal():
    size = (192, 108)
    entry = R.rot_y(0.22) @ R.rot_x(0.12) @ R.rot_z(-0.2)
    exit = R.translate((3, 0.8, -5)) @ R.rot_y(0.65) @ R.rot_z(0.35)
    polygon = [(-0.65, -0.55), (0.65, -0.55), (0.65, 0.55), (0.24, 0.55), (0.24, 0.35), (-0.65, 0.35)]
    link = P.portal((polygon, entry), exit)

    def card(st, rgb, pose, centre, width):
        sprite = np.ones((4, 4, 4), np.float32)
        sprite[..., :3] = rgb
        c = st.card(sprite, 0, 0, width, y=0, sink=0, bend=0, layers=1, lit=0, shadow=False, foot=False)
        c.model = pose @ R.translate(np.asarray(centre) - (0, width / 2, 0))

    def exterior(st):
        st.finish = False
        st.beam = st.haze_k = 0
        card(st, (0, 0, 1), entry, (0, 0, -2), 8)
        card(st, (0, 1, 0), entry, (0.23, -0.12, 0.4), 0.22)

    def destination(st):
        st.finish = False
        st.beam = st.haze_k = 0
        st.exposure = 0.7
        card(st, (1, 1, 0), exit, (0, 0, -1.6), 8)
        card(st, (1, 0, 0), exit, (0, 0, 0.55), 8)  # between virtual eye and the exit on approach
        card(st, (1, 0, 1), exit, (-0.6, 0.26, -0.9), 0.25)

    def cam(t):
        eye = np.array((0, 0, 2.45 - t))
        return P._transform_camera(R.Camera(eye, eye + (0.045, -0.06, -1), max_coc=0), entry)

    virtual = link.camera(cam(0))
    assert np.allclose(virtual.up, exit[:3, 1])
    initial = cam(0)
    assert np.allclose(R.look_at(virtual.eye, virtual.target, virtual.up) @ exit,
                       R.look_at(initial.eye, initial.target, initial.up) @ entry)

    def torch(t):
        return R.Torch((0, 3, 2), (0, 0, 0), intensity=0)

    frames = {}
    a = P.Shot(exterior, cam, torch, dur=3, name="exterior")
    b = P.Shot(destination, None, torch, dur=0.3, name="destination")
    report = P.transition(a, b, portal=link, size=size, fps=10,
                          write=lambda fr, info: frames.update({info["frame"]: fr}))
    assert report["cut_index"] == 25
    assert report["last_match"] == report["first_match"] == (0, 0)
    assert report["align_frames"] == (13, 24)
    assert report["start_roll"] == 0 and report["cross_roll"] == -11.459
    assert report["start_face_angle"] > 4 and report["cross_face_angle"] == 0
    frame = frames[0]
    vp = R.perspective(38, size[0] / size[1], 0.05, 60) @ R.look_at(cam(0).eye, cam(0).target)

    def pixel(point):
        xy, _ = R.project(vp, [entry[:3, :3] @ point], size)
        x, y = xy[0].astype(int)
        return frame[y, x].astype(int)

    assert np.array_equal(pixel((-0.15, 0.08, 0)), frames[25][54, 96])  # exact destination grade
    assert pixel((0.23, -0.12, 0.4))[1] > 200 and pixel((0.23, -0.12, 0.4))[0] == 0
    assert pixel((-0.40, 0.45, 0))[2] > 200  # the concave notch
    assert pixel((0.42, 0.43, 0))[0] > 140  # upper-right lobe, top-first screen coordinates
    # A magenta feature at a matching screen ray checks orientation and live virtual parallax.
    q, _ = R.project(vp, [entry[:3, :3] @ (-0.6, 0.26, -0.9)], size)
    x, y = q[0].astype(int)
    assert frame[y, x, 0] > 140 and frame[y, x, 1] == 0 and frame[y, x, 2] > 140
    print("PASS level start, late roll and aim, concave aperture, foreground depth, exit clip, destination grade and crossing")


if __name__ == "__main__":
    with gpu_lock("test"): test_portal()

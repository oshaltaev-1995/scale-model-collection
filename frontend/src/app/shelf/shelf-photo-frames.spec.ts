import { TestBed } from '@angular/core/testing';
import { of, Subject, throwError } from 'rxjs';
import { CollectionService, type ItemMedia } from '../core/collection.service';
import { PhotoPositions } from '../ui/photo-frame';
import { ShelfPhotoFrames } from './shelf-photo-frames';

const id = '45ca9a55-6fc8-4870-8191-203a28cc0c76';
const key = 'oma.photoFrame.' + id;
const first = { x: 10, y: 90 };
const last = { x: 50, y: 50 };
function setup() {
  const setMediaFrame = vi.fn().mockReturnValue(of({}));
  TestBed.configureTestingModule({
    providers: [
      PhotoPositions,
      ShelfPhotoFrames,
      { provide: CollectionService, useValue: { setMediaFrame } },
    ],
  });
  return {
    frames: TestBed.inject(ShelfPhotoFrames),
    positions: TestBed.inject(PhotoPositions),
    setMediaFrame,
  };
}
describe('Saving a personal photo frame', () => {
  afterEach(() => {
    localStorage.removeItem(key);
    TestBed.resetTestingModule();
  });

  it('only imports legacy browser framing for a ready photo without a saved position', () => {
    const { frames, positions, setMediaFrame } = setup();
    localStorage.setItem(key, JSON.stringify(first));
    const row = { id, processing_status: 'ready' } as ItemMedia;
    frames.restore([{ ...row, frame: last }]);
    expect(positions.get(id)).toEqual(last);
    frames.restore([{ ...row, frame: null, processing_status: 'processing' }]);
    expect(setMediaFrame).not.toHaveBeenCalled();
    frames.restore([{ ...row, frame: null }]);
    expect(setMediaFrame).toHaveBeenCalledExactlyOnceWith(id, first);
  });

  it('keeps gesture order on a slow connection and ignores stale gallery data during a save', async () => {
    const { frames, positions, setMediaFrame } = setup();
    const firstWrite = new Subject<ItemMedia>();
    setMediaFrame.mockReturnValueOnce(firstWrite);
    const pending = frames.save(id, first);
    positions.set(id, last);
    const newest = frames.save(id, last);
    frames.restore([{ id, frame: first } as ItemMedia]);
    expect(positions.get(id)).toEqual(last);
    expect(setMediaFrame).toHaveBeenCalledTimes(1);
    firstWrite.next({} as ItemMedia);
    await Promise.all([pending, newest]);
    expect(setMediaFrame).toHaveBeenLastCalledWith(id, last);
    expect(frames.hasError()).toBe(false);
  });

  it('retries an interrupted write without re-uploading and forgets failures on removal', async () => {
    const { frames, setMediaFrame } = setup();
    const failure = throwError(() => new Error('offline'));
    setMediaFrame.mockReturnValueOnce(failure);
    await frames.save(id, first);
    expect(frames.hasError()).toBe(true);
    frames.retry();
    await vi.waitFor(() => expect(frames.hasError()).toBe(false));
    expect(setMediaFrame).toHaveBeenCalledTimes(2);
    expect(setMediaFrame).toHaveBeenLastCalledWith(id, first);
    setMediaFrame.mockReturnValueOnce(failure);
    await frames.save(id, last);
    frames.forget(id);
    frames.retry();
    expect(frames.hasError()).toBe(false);
    expect(setMediaFrame).toHaveBeenCalledTimes(3);
  });
});

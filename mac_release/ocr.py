from io import BytesIO

from Foundation import NSData
import Vision
import objc

from converters.common import check_cancel


def image_to_text(image, config, *, cancel=None):
    check_cancel(cancel)
    with objc.autorelease_pool():
        buf = BytesIO()
        image.save(buf, format="PNG")
        raw = buf.getvalue()
        data = NSData.dataWithBytes_length_(raw, len(raw))
        handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(data, {})
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        request.setRecognitionLanguages_(["pt-BR", "en-US"])
        request.setUsesLanguageCorrection_(True)
        ok, error = handler.performRequests_error_([request], None)
        check_cancel(cancel)
        if not ok:
            raise RuntimeError(f"OCR do macOS: {error}")
        lines = []
        for result in request.results() or []:
            best = result.topCandidates_(1)
            if best:
                lines.append(str(best[0].string()))
        return "\n".join(lines)

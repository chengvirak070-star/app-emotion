"""Setup step 3: check the webcam works. Press Q to quit."""
import cv2

cap = cv2.VideoCapture(0)
while cap.isOpened():
    ok, frame = cap.read()
    if not ok:
        break
    cv2.imshow("Webcam test - press Q to quit", cv2.flip(frame, 1))
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break
cap.release()
cv2.destroyAllWindows()

"""main() 루프 연기 테스트(화면 없이): 메뉴 → 설명서 → 메뉴 → 시작 → 키 없이 진행 → 방향키 → 종료까지 예외가 없어야 한다.
사용: python -I maze/smoke_main.py"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
import tempfile
os.environ["AI_MAZE_RECORDS"] = os.path.join(tempfile.mkdtemp(), "records.json")  # 진짜 기록 파일을 건드리지 않게
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pygame
import main as game_main

pygame.init()
pygame.display.set_mode((10, 10))
key = lambda k: pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k))
click = lambda pos: pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
rects = game_main.menu_rects()

key(pygame.K_DOWN)                       # 메뉴에서 '설명서'(둘째 버튼)를 키보드로 선택해 열기
key(pygame.K_RETURN)
key(pygame.K_RIGHT)                      # 설명서 쪽 넘기기
key(pygame.K_RIGHT)
key(pygame.K_LEFT)
click(game_main.MANUAL_BTNS["next"].center)
click(game_main.MANUAL_BTNS["back"].center)   # 마우스로 메뉴로 돌아가기
click(rects[0].center)                   # 마우스로 '게임 시작하기' → 모드 선택 화면
click(game_main.mode_rects()[0].center)  # 마우스로 '빠른 체험' 시작
key(pygame.K_n)                          # 화살이 없을 때 발사: 아무 일도 없어야 함
key(pygame.K_b)                          # 폭탄이 없을 때 던지기: 아무 일도 없어야 함
key(pygame.K_m)                          # 소리 끄기
key(pygame.K_m)                          # 소리 켜기
key(pygame.K_p)                          # 일시정지
key(pygame.K_DOWN)
key(pygame.K_RIGHT)                      # 효과음 크기 올리기
key(pygame.K_DOWN)
key(pygame.K_LEFT)                       # 배경 음악 크기 내리기
key(pygame.K_p)                          # 계속하기
key(pygame.K_ESCAPE)                     # 게임 중 Esc: 메뉴로
key(pygame.K_RETURN)                     # 선택은 여전히 '게임 시작하기'일 수도 있고 '설명서'일 수도 있음: 어느 쪽이든 안전해야 함
key(pygame.K_ESCAPE)
key(pygame.K_UP)
key(pygame.K_RETURN)                     # 위로 한 칸 이동한 항목 실행
pygame.time.set_timer(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT), 900)
pygame.time.set_timer(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN), 700)
pygame.time.set_timer(pygame.event.Event(pygame.QUIT), 4000, loops=1)
game_main.main()
print("OK: main() 루프 정상 종료")

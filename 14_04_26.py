### ЧТО НУЖНО СДЕЛАТЬ:
### - (ГОТОВО) дописать клиент (увеличить обороты при проезде прямо, при повороте - НЕ трогать)
### - (ГОТОВО) добавить точку, куда едит робот при отсутствии ВСЕХ фигур (центр. Нужно ещё сделать так, чтобы
### робот сохранял маршрут и не ездил туда, когда фигур нет, а маршрут - активен)
### - (ГОТОВО) чуть расширить границы
### - пофиксить обход (радиус)
### - (УЖЕ НЕ ИНВАЛИД) сделать так, чтобы робот ездил НЕ КАК ИНВАЛИД
### - (ГОТОВО) сделать поуже робота (пересобрать основу)

"""
Серверная часть, её НЕ ТРОГАТЬ
"""

import socket
import pickle
import time
import pygame

isThisGuyOnCenter = False

pygame.mixer.init()
DIMOOOOOOOOOOOOOOON = pygame.mixer.Sound('dimon.mp3')
suuuuuuuuuuu = pygame.mixer.Sound('suuuuuuuuuuu.mp3')

hostAddress = '98:3B:8F:C7:1A:2C'
channel = 4
backlog = 1
mySocket = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
mySocket.bind((hostAddress, channel))
print("проверка работы клиента")
mySocket.listen()
print("соединение...")
client, address = mySocket.accept()
client.settimeout(1.0)

"""
ОСНОВНОЙ КОД
"""
print("coolbot connected")

import cv2
import numpy as np
from math import sqrt, atan2, degrees, pi

# ==============================
# КОНФИГУРАЦИЯ ПАРАМЕТРОВ
# ==============================

# Диапазоны цветов в HSV (оптимизировано для скорости)
COLOR_RANGES = {
    'yellow': (np.array([15, 103, 138]), np.array([100, 255, 255])),
    'purple': (np.array([115, 60, 60]), np.array([140, 255, 255])),
    'green': (np.array([45, 45, 60]), np.array([100, 255, 255])),
    'red': (np.array([0, 95, 95]), np.array([15, 255, 255])),
    'blue': (np.array([92, 45, 65]), np.array([115, 255, 255]))
}

# Цвета для отрисовки (BGR)
DRAW_COLORS = {
    'Blue': (255, 0, 0),
    'Red': (0, 0, 255),
    'Green': (0, 255, 0),
    'Dark Green': (0, 128, 0),
    'Yellow': (0, 255, 255),
    'Purple': (255, 0, 255)
}

# Конфиг
CONFIG = {
    'delta_angles_ROBOT_FIGURE': 3.0,
    'Xmin': 80, 'Xmax': 550,
    'Ymin': 55, 'Ymax': 490,
    'botXmin': 0, 'botXmax': 600,
    'MIN_BIG_AREA_YELLOW': 250,
    'MIN_BIG_AREA_PURPLE': 250,
    'MAX_SMALL_AREA': 190,
    'OBSTACLE_AVOIDANCE_RADIUS': 30,
    'SEND_INTERVAL': 0.1,
    'TURN_DIRECTION_HYSTERESIS': 5.0,
    'ITEM_CAPTURE_DISTANCE': 12,
    'FINAL_POINT_DISTANCE': 30,
    'GRID_MIN_AREA': 180,
    'FRAME_WIDTH': 640,
    'FRAME_HEIGHT': 480,
    'SAFE_MARGIN': 25,
    'SPECIAL_BURST_COUNT': 3,
    'SPECIAL_BURST_INTERVAL': 0.06,
    'SPECIAL_RETRY_DELAY': 0.14,
    'SPECIAL_SETTLE_DELAY': 0.2,
    'SPECIAL_POST_DELAY': 0.45,
    'SPECIAL_HOLD_AFTER_SUCCESS': 1.2,
}

# Целевые углы в зависимости от цвета объектов
TARGET_CORNERS = {
    "Red": (85, 75),
    "Blue": (70, 315),
    "Dark Green": (570, 315),
    "Green": (560, 75),
    "Yellow": (320, 239),
    "Purple": (320, 240),
    "Center_end": (325, 195)
}

# ==============================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==============================

def calculate_distance(p1, p2):
    """Евклидово расстояние между двумя точками"""
    return sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

def calculate_angle(p1, p2):
    """Вычисляет угол между горизонталью и линией p1->p2 в градусах (0-360)"""
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    angle_deg = degrees(atan2(dy, dx)) % 360
    return angle_deg

def angle_difference_deg(angle1, angle2):
    """Вычисляет минимальную разницу между двумя углами в градусах"""
    diff = (angle2 - angle1) % 360
    return 360 - diff if diff > 180 else diff

def line_intersects_circle(p1, p2, center, radius):
    """Проверяет, пересекает ли линия p1-p2 круг"""
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    fx, fy = center[0] - p1[0], center[1] - p1[1]
    
    seg_len_sq = dx*dx + dy*dy
    
    if seg_len_sq > 0:
        t = max(0, min(1, (fx*dx + fy*dy) / seg_len_sq))
    else:
        t = 0
    
    closest_x = p1[0] + t * dx
    closest_y = p1[1] + t * dy
    
    return sqrt((center[0] - closest_x)**2 + (center[1] - closest_y)**2) <= radius

def get_avoidance_point(start, goal, obstacle, radius, side, frame_width, frame_height):
    """Получает точку обхода препятствия с указанной стороны"""
    dx, dy = goal[0] - start[0], goal[1] - start[1]
    length = sqrt(dx*dx + dy*dy)
    
    if length > 0:
        dx /= length
        dy /= length
    
    # Векторы перпендикуляров
    if side == "left":
        perp = (-dy, dx)
    else:  # "right"
        perp = (dy, -dx)
    
    # Вычисляем точку обхода
    avoid_x = int(obstacle[0] + perp[0] * radius * 1.5)
    avoid_y = int(obstacle[1] + perp[1] * radius * 1.5)
    
    # Ограничиваем границами кадра с безопасным отступом
    safe_margin = 20
    avoid_x = max(safe_margin, min(avoid_x, frame_width - safe_margin))
    avoid_y = max(safe_margin, min(avoid_y, frame_height - safe_margin))
    
    return (avoid_x, avoid_y)

def find_path_with_obstacle_avoidance(start, goal, obstacles, radius, frame_width, frame_height):
    """Находит путь от start до goal с обходом препятствий"""
    if not obstacles:
        return [start, goal]
    
    blocking_obstacles = []
    for obstacle in obstacles:
        if line_intersects_circle(start, goal, obstacle, radius):
            blocking_obstacles.append(obstacle)
    
    if not blocking_obstacles:
        return [start, goal]
    
    # Сортируем по расстоянию до старта
    blocking_obstacles.sort(key=lambda obs: calculate_distance(start, obs))
    
    path = [start]
    current = start
    
    for obstacle in blocking_obstacles:
        if not line_intersects_circle(current, goal, obstacle, radius):
            continue
        
        # Определяем сторону обхода
        cross = (goal[0] - start[0]) * (obstacle[1] - start[1]) - \
                (goal[1] - start[1]) * (obstacle[0] - start[0])
        side = "right" if cross > 0 else "left"
        
        avoid_point = get_avoidance_point(
            current, goal, obstacle, radius, side, frame_width, frame_height
        )
        
        # Проверяем валидность точки обхода
        point_valid = all(
            calculate_distance(avoid_point, obs) >= radius * 0.8 
            for obs in obstacles
        )
        
        # Дополнительная проверка: точка не должна быть слишком близко к краю
        edge_ok = (
            CONFIG['SAFE_MARGIN'] < avoid_point[0] < frame_width - CONFIG['SAFE_MARGIN'] and
            CONFIG['SAFE_MARGIN'] < avoid_point[1] < frame_height - CONFIG['SAFE_MARGIN']
        )
        
        if point_valid and edge_ok:
            path.append(avoid_point)
            current = avoid_point
    
    path.append(goal)
    return path

# ==============================
# КЛАССЫ ДЛЯ УПРАВЛЕНИЯ СОСТОЯНИЕМ
# ==============================

class RobotController:
    """Управляет состоянием робота и отправкой команд"""
    def __init__(self, client_connection):
        self.client = client_connection
        self.last_send_time = 0
        self.last_turn_direction = None
        self.move_left = False
        self.send_timeout = 0.2
        self.commands = {
            'stop': 0,
            'forward': 1,
            'right': 2,
            'left': 3,
            'special': 5
        }

    def _send_bytes(self, payload):
        """Отправляет короткую команду без зависания на Bluetooth-сокете."""
        previous_timeout = None
        try:
            previous_timeout = self.client.gettimeout()
        except Exception:
            previous_timeout = None

        try:
            self.client.setblocking(False)
            sent = self.client.send(payload)
            return sent == len(payload)
        except BlockingIOError:
            print("Сокет занят, команда пока не отправлена")
            return False
        except socket.timeout:
            print("Таймаут отправки команды")
            return False
        except OSError as e:
            print(f"Ошибка сокета при отправке команды: {e}")
            return False
        finally:
            try:
                self.client.setblocking(True)
                self.client.settimeout(previous_timeout if previous_timeout is not None else self.send_timeout)
            except Exception:
                pass
    
    def send_command(self, command_name, current_time=None, force=False):
        """Отправляет команду роботу с учетом интервала"""
        if current_time is None:
            current_time = time.time()

        if not force and current_time - self.last_send_time < CONFIG['SEND_INTERVAL']:
            return False
        
        command_code = self.commands.get(command_name)
        if command_code is not None:
            bytes_to_send = pickle.dumps(command_code)
            try:
                if not self._send_bytes(bytes_to_send):
                    return False
                self.last_send_time = current_time
                
                if command_name == "special":
                    print(f"=== SPECIAL COMMAND ({command_code}) SENT! ===")
                else:
                    print(f"command: {command_name}")
                
                return True
            except Exception as e:
                print(f"Ошибка отправки команды {command_name}: {e}")
                return False
        return False
            
    def update_turn_direction(self, angle_diff, raw_diff, turn_left):
        """Обновляет направление поворота с учетом гистерезиса и явного условия ≥180°"""
        # Явное условие: если raw_diff >= 180, то точно поворачиваем влево
        if raw_diff >= 180:
            self.move_left = True
            self.last_turn_direction = "left"
            return self.move_left
        
        # Для остальных случаев — старая логика с гистерезисом
        if (self.last_turn_direction and 
            angle_diff < CONFIG['TURN_DIRECTION_HYSTERESIS']):
            if self.last_turn_direction == "left":
                self.move_left = True
            else:
                self.move_left = False
        else:
            self.move_left = turn_left
            if angle_diff >= CONFIG['TURN_DIRECTION_HYSTERESIS']:
                self.last_turn_direction = "left" if turn_left else "right"
        
        return self.move_left

class PathPlanner:
    """Планирует и управляет маршрутом робота"""
    def __init__(self):
        self.optimal_path = None
        self.captured_items = []
        self.current_target_index = 1
        self.route_completed = False
        self.special_sent = False
        self.awaiting_special = False
        self.route_requires_special = True
        self.last_special_time = 0
        self.special_attempts = 0
        self.special_wait_until = 0
        self.special_hold_until = 0

    def check_final_point_reached(self, robot_front):
        """Проверяет достижение конечной точки"""
        if (not robot_front or not self.optimal_path or 
            len(self.optimal_path) < 2):
            return False
        
        final_point = self.optimal_path[-1]
        distance = calculate_distance(robot_front, final_point)
        
        if distance < CONFIG['FINAL_POINT_DISTANCE'] and not self.route_completed:
            suuuuuuuuuuu.play()
            print(f"Финиш! Дистанция: {distance:.1f}, Предел: {CONFIG['FINAL_POINT_DISTANCE']}")
            print(f"Робот: {robot_front}, Цель: {final_point}")
            self.route_completed = True
            self.awaiting_special = self.route_requires_special
            self.special_attempts = 0
            self.special_wait_until = time.time() + CONFIG['SPECIAL_SETTLE_DELAY']
            return True
        
        return False

    def find_optimal_path(self, start, points, end, obstacles, frame_width, frame_height):
        """Находит оптимальный путь с обходом препятствий"""
        if not points:
            return [start, end]
        
        # Сортируем точки по координатам для детерминированного маршрута
        points_sorted = sorted(points, key=lambda p: (p[0], p[1]))
        
        full_path = [start]
        unvisited = points_sorted.copy()
        current = start
        
        while unvisited:
            # Находим ближайшую точку
            nearest = min(unvisited, key=lambda p: calculate_distance(current, p))
            
            # Добавляем путь к ближайшей точке
            segment = find_path_with_obstacle_avoidance(
                current, nearest, obstacles, 
                CONFIG['OBSTACLE_AVOIDANCE_RADIUS'],
                frame_width, frame_height
            )
            
            if len(segment) > 1:
                full_path.extend(segment[1:])
            
            current = nearest
            unvisited.remove(nearest)
        
        # Добавляем путь к конечной точке
        final_segment = find_path_with_obstacle_avoidance(
            current, end, obstacles, 
            CONFIG['OBSTACLE_AVOIDANCE_RADIUS'],
            frame_width, frame_height
        )
        
        if len(final_segment) > 1:
            full_path.extend(final_segment[1:])
        
        return full_path
    
    def check_item_captured(self, robot_front):
        """Проверяет захват текущего предмета"""
        if (not robot_front or not self.optimal_path or 
            self.current_target_index >= len(self.optimal_path) - 1):
            return False
        
        current_target = self.optimal_path[self.current_target_index]
        
        if (current_target not in self.captured_items and
            calculate_distance(robot_front, current_target) < CONFIG['ITEM_CAPTURE_DISTANCE']):
            
            self.captured_items.append(current_target)
            self.current_target_index += 1
            
            print(f"✓ Предмет {self.current_target_index-1} захвачен!")
            
            DIMOOOOOOOOOOOOOOON.play()
            
            if self.current_target_index < len(self.optimal_path):
                next_target = self.optimal_path[self.current_target_index]
                print(f"→ Переход к точке {self.current_target_index} ({next_target})")
            
            return True
        
        return False
    
    def reset_for_new_route(self, require_special=True):
        """Сбрасывает состояние для нового маршрута"""
        self.current_target_index = 1
        self.captured_items = []
        self.route_completed = False
        self.special_sent = False
        self.awaiting_special = False
        self.route_requires_special = require_special
        self.special_attempts = 0
        self.special_wait_until = 0
        self.special_hold_until = 0

class ObjectDetector:
    """Обнаруживает и классифицирует объекты на кадре"""
    def __init__(self):
        self.objects_info = []
        self.all_objects_info = []
        self.robot_front = None
        self.robot_back = None
    
    def process_frame(self, frame, hsv):
        """Обрабатывает кадр и обнаруживает объекты"""
        self.objects_info = []
        self.all_objects_info = []
        self.robot_front = None
        self.robot_back = None
        
        # Создаем маски для всех цветов
        masks = {}
        for color_name, (lower, upper) in COLOR_RANGES.items():
            masks[color_name] = cv2.inRange(hsv, lower, upper)
        
        # Обрабатываем каждый цвет
        color_handlers = {
            'yellow': self._handle_yellow,
            'purple': self._handle_purple,
            'green': self._handle_green,
            'red': self._handle_red_blue,
            'blue': self._handle_red_blue
        }
        
        for color_name, mask in masks.items():
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            handler = color_handlers.get(color_name)
            if handler:
                handler(contours, frame, color_name)
    
    def _handle_yellow(self, contours, frame, color_name):
        """Обрабатывает жёлтые объекты (задняя часть робота)"""
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > CONFIG['MIN_BIG_AREA_YELLOW']:
                x, y, w, h = cv2.boundingRect(contour)
                if CONFIG['botXmin'] <= x <= CONFIG['botXmax']:
                    center = (x + w//2, y + h//2)
                    self.robot_back = center
                    self._draw_object(frame, contour, center, "ROBOT BACK", DRAW_COLORS['Yellow'])
                    self.all_objects_info.append(['Yellow', center, "ROBOT", area])
    
    def _handle_purple(self, contours, frame, color_name):
        """Обрабатывает фиолетовые объекты (передняя часть робота)"""
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > CONFIG['MIN_BIG_AREA_PURPLE']:
                x, y, w, h = cv2.boundingRect(contour)
                if CONFIG['botXmin'] <= x <= CONFIG['botXmax']:
                    center = (x + w//2, y + h//2)
                    self.robot_front = center
                    self._draw_object(frame, contour, center, "ROBOT FRONT", DRAW_COLORS['Purple'])
                    self.all_objects_info.append(['Purple', center, "ROBOT", area])
    
    def _handle_green(self, contours, frame, color_name):
        """Обрабатывает зелёные объекты (цели)"""
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if CONFIG['Xmin'] <= x <= CONFIG['Xmax'] and CONFIG['Ymin'] <= y <= CONFIG['Ymax']:
                area = cv2.contourArea(contour)
                center = (x + w//2, y + h//2)
                
                if area > CONFIG['GRID_MIN_AREA']:
                    color = DRAW_COLORS['Dark Green']
                    obj_name = "Dark Green"
                elif area > CONFIG['MAX_SMALL_AREA']:
                    color = DRAW_COLORS['Green']
                    obj_name = "Green"
                else:
                    continue
                
                self._draw_object(frame, contour, center, obj_name, color)
                self.objects_info.append([color, center, obj_name, area])
                self.all_objects_info.append([color, center, obj_name, area])
    
    def _handle_red_blue(self, contours, frame, color_name):
        """Обрабатывает красные и синие объекты (цели)"""
        color = DRAW_COLORS['Red'] if color_name == 'red' else DRAW_COLORS['Blue']
        obj_name = "Red" if color_name == 'red' else "Blue"
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if (CONFIG['Xmin'] <= x <= CONFIG['Xmax'] and 
                CONFIG['Ymin'] <= y <= CONFIG['Ymax']):
                area = cv2.contourArea(contour)
                
                if 10 < area < 250:
                    center = (x + w//2, y + h//2)
                    self._draw_object(frame, contour, center, obj_name, color)
                    self.objects_info.append([color, center, obj_name, area])
                    self.all_objects_info.append([color, center, obj_name, area])
    
    def _draw_object(self, frame, contour, center, label, color):
        """Рисует объект на кадре"""
        epsilon = 0.02 * cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, epsilon, True)
        
        cv2.drawContours(frame, [approx], 0, color, 2)
        cv2.circle(frame, center, 5, color, -1)
        cv2.putText(frame, label, (center[0] - 40, center[1] - 15), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

# ==============================
# ОСНОВНОЙ ЦИКЛ ПРОГРАММЫ
# ==============================

def main():
    global isThisGuyOnCenter
    
    robot_controller = RobotController(client)
    path_planner = PathPlanner()
    object_detector = ObjectDetector()
    
    vid = cv2.VideoCapture(0)
    if not vid.isOpened():
        print("Ошибка: не удалось открыть камеру")
        return
    
    print("Система инициализирована. Нажмите 'q' для выхода.")
    
    while True:
        ret, frame = vid.read()
        if not ret:
            break
        
        frame_height, frame_width = frame.shape[:2]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        object_detector.process_frame(frame, hsv)
        
        robot_front = object_detector.robot_front
        robot_back = object_detector.robot_back
        objects_info = object_detector.objects_info

        current_time = time.time()

        # ==============================
        # ОСНОВНАЯ ЛОГИКА
        # ==============================
        if robot_front and robot_back:
            special_pending = (
                path_planner.route_completed and
                path_planner.route_requires_special and
                not path_planner.special_sent
            )
            
            # Фильтруем целевые объекты (не робот)
            target_objects = [
                obj for obj in objects_info 
                if obj[2] not in ["ROBOT", "Yellow", "Purple"]
            ]
            
            # === СЛУЧАЙ 1: ЕСТЬ ЦЕЛЕВЫЕ ОБЪЕКТЫ ===
            if target_objects:
                isThisGuyOnCenter = False
                
                # Находим ближайший объект
                closest_obj = min(
                    target_objects, 
                    key=lambda obj: calculate_distance(robot_front, obj[1])
                )
                
                current_color = closest_obj[2]
                target_corner = TARGET_CORNERS.get(current_color, (frame_width//2, frame_height//2))
                
                # Группируем объекты одного цвета
                same_color_objects = [
                    obj[1] for obj in target_objects 
                    if obj[2] == current_color
                ]
                
                # Все объекты кроме текущего цвета считаем препятствиями
                obstacle_centers = [
                    obj[1] for obj in object_detector.all_objects_info
                    if obj[2] not in ["ROBOT", current_color]
                ]
                
                # Рисуем препятствия
                for center in obstacle_centers:
                    cv2.circle(frame, center, CONFIG['OBSTACLE_AVOIDANCE_RADIUS'], (128,128,128), 2)
                
                # Строим новый маршрут только если:
                # 1. Нет текущего маршрута
                # 2. Маршрут завершен и special уже отправлен
                # 3. Робот в состоянии ожидания special, но special уже отправлен
                need_new_route = (
                    not special_pending and (
                        path_planner.optimal_path is None or
                        (
                            path_planner.route_completed and
                            path_planner.special_sent and
                            current_time >= path_planner.special_hold_until
                        ) or
                        (
                            path_planner.awaiting_special and
                            path_planner.special_sent and
                            current_time >= path_planner.special_hold_until
                        )
                    )
                )
                
                if need_new_route:
                    path_planner.optimal_path = path_planner.find_optimal_path(
                        robot_front, same_color_objects, target_corner,
                        obstacle_centers, frame_width, frame_height
                    )
                    path_planner.reset_for_new_route(require_special=True)
                    print(f"Маршрут к {current_color}")
            
            # === СЛУЧАЙ 2: НЕТ ЦЕЛЕВЫХ ОБЪЕКТОВ, НО МАРШРУТ АКТИВЕН ===
            elif path_planner.optimal_path and not path_planner.route_completed:
                # Продолжаем движение по текущему маршруту
                pass
            
            # === СЛУЧАЙ 3: ВООБЩЕ НЕТ ОБЪЕКТОВ И МАРШРУТ ЗАВЕРШЕН ===
            elif (
                not isThisGuyOnCenter and
                not special_pending and
                not path_planner.awaiting_special and
                (path_planner.route_completed or path_planner.optimal_path is None)
            ):
                center_point = TARGET_CORNERS["Center_end"]
                
                # Проверяем, не находимся ли мы уже в центре
                distance_to_center = calculate_distance(robot_front, center_point)
                if distance_to_center > CONFIG['FINAL_POINT_DISTANCE']:
                    # Строим прямой маршрут до центра
                    path_planner.optimal_path = [robot_front, center_point]
                    path_planner.reset_for_new_route(require_special=False)
                    isThisGuyOnCenter = True
                    print(f"→ Едем в центр {center_point}")
            
            # ==============================
            # ПРОВЕРКА ЗАХВАТА И ФИНИША
            # ==============================
            
            # Проверяем захват предмета (только если маршрут активен)
            if path_planner.optimal_path and not path_planner.route_completed:
                path_planner.check_item_captured(robot_front)
                
                # Проверяем достижение финальной точки
                path_planner.check_final_point_reached(robot_front)
            
            # ==============================
            # ОБРАБОТКА SPECIAL КОМАНДЫ
            # ==============================
            if path_planner.awaiting_special and not path_planner.special_sent:
                robot_controller.send_command('stop', current_time, force=True)

                if current_time >= path_planner.special_wait_until:
                    burst_success_count = 0
                    path_planner.special_attempts += 1

                    robot_controller.send_command('stop', time.time(), force=True)
                    time.sleep(0.03)

                    for _ in range(CONFIG['SPECIAL_BURST_COUNT']):
                        if robot_controller.send_command('special', time.time(), force=True):
                            burst_success_count += 1
                        time.sleep(CONFIG['SPECIAL_BURST_INTERVAL'])

                    if burst_success_count > 0:
                        path_planner.special_sent = True
                        path_planner.awaiting_special = False
                        path_planner.last_special_time = time.time()
                        path_planner.special_hold_until = time.time() + CONFIG['SPECIAL_HOLD_AFTER_SUCCESS']
                        print(
                            f"SPECIAL отправлен успешно "
                            f"(серия {path_planner.special_attempts}, доставок: {burst_success_count}/{CONFIG['SPECIAL_BURST_COUNT']})"
                        )

                        # Даём время на выполнение special
                        time.sleep(CONFIG['SPECIAL_POST_DELAY'])
                    else:
                        path_planner.special_wait_until = time.time() + CONFIG['SPECIAL_RETRY_DELAY']
                        print(f"SPECIAL не ушёл, повторяем (серий: {path_planner.special_attempts})")
            
            # ==============================
            # ОТРИСОВКА МАРШРУТА
            # ==============================
            if path_planner.optimal_path:
                pts = np.array(path_planner.optimal_path, dtype=np.int32)
                cv2.polylines(frame, [pts], False, (0,255,0), 2)
                
                # Отмечаем текущую цель
                if (not path_planner.route_completed and 
                    path_planner.current_target_index < len(path_planner.optimal_path)):
                    current_target = path_planner.optimal_path[path_planner.current_target_index]
                    cv2.circle(frame, current_target, 8, (0,0,255), 2)
            
            # ==============================
            # ДВИЖЕНИЕ ПО МАРШРУТУ
            # ==============================
            if (path_planner.optimal_path and 
                not path_planner.route_completed and 
                not path_planner.awaiting_special):
                
                # Определяем текущую целевую точку
                if path_planner.current_target_index < len(path_planner.optimal_path):
                    target_point = path_planner.optimal_path[path_planner.current_target_index]
                else:
                    target_point = path_planner.optimal_path[-1]
                
                # Вычисляем углы
                target_angle = calculate_angle(robot_back, target_point)
                current_angle = calculate_angle(robot_back, robot_front)
                
                raw_diff = (target_angle - current_angle) % 360
                angle_diff = angle_difference_deg(target_angle, current_angle)
                
                # Определяем направление поворота
                turn_left = angle_diff > 180
                robot_controller.update_turn_direction(angle_diff, raw_diff, turn_left)
                
                # Выбираем команду
                if angle_diff <= CONFIG['delta_angles_ROBOT_FIGURE']:
                    robot_controller.send_command('forward', current_time)
                elif robot_controller.move_left:
                    robot_controller.send_command('left', current_time)
                else:
                    robot_controller.send_command('right', current_time)
            else:
                # Если не движемся по маршруту и не ждем special - стоим
                if current_time < path_planner.special_hold_until:
                    robot_controller.send_command('stop', current_time, force=True)
                elif not path_planner.awaiting_special:
                    robot_controller.send_command('stop', current_time)
        
        else:
            # Робот не обнаружен
            robot_controller.send_command('stop', current_time)
        
        # Отображаем статус
        status_text = f"Objects: {len([obj for obj in objects_info if obj[2] not in ['ROBOT', 'Yellow', 'Purple']])}"
        if path_planner.route_completed:
            status_text += " | ROUTE COMPLETED"
        if path_planner.awaiting_special:
            status_text += " | AWAITING SPECIAL"
        if path_planner.special_sent:
            status_text += " | SPECIAL SENT"
        if current_time < path_planner.special_hold_until:
            status_text += " | SPECIAL HOLD"
        if isThisGuyOnCenter:
            status_text += " | AT CENTER"
        
        cv2.putText(frame, status_text, (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 2)
        
        cv2.imshow("Robot", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    vid.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
